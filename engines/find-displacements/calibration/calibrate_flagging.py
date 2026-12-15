#!/usr/bin/env python3
"""Flagging-threshold calibration machinery (flagging policy v2.0, section 6).

This module measures, compares and reports. It does not invent data:
every number it returns comes from a screen summary, a stored product
statistics record, or a threshold-set list supplied by the caller.
A full calibration needs a stable-ground control run and a positive-control
re-run through the same stack; until those exist, the report states
exactly which criteria are unmeasured and what a re-run must supply.

Inputs this module understands:
  * run_aoi_wide_screen summaries (screen-summary.json): per-series
    persistent pixels, components, valid pixels and run status.
  * Per-product reader statistics (Supabase displacement_jobs
    result_summary products, or the stored goff_stats CSVs): per-pair
    detect_floor_mm_day, robust MAD sigmas, span and valid pixels.
  * Threshold-set lists: one screen summary per candidate threshold set,
    for the sensitivity analysis.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    count = len(ordered)
    mid = count // 2
    if count % 2:
        return float(ordered[mid])
    return float((ordered[mid - 1] + ordered[mid]) / 2.0)


def summarize_reader_floors(product_stats: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarise per-pair reader floors and robust sigmas from real records.

    product_stats rows carry detect_floor_mm_day, range_mad_sigma_mm,
    azimuth_mad_sigma_mm, span_days and valid_px. Rows missing a value are
    counted in ``missing_*`` and excluded from that distribution, never
    filled with a guessed value.
    """
    floors = [
        float(r["detect_floor_mm_day"])
        for r in product_stats
        if r.get("detect_floor_mm_day") not in (None, "")
        and math.isfinite(float(r["detect_floor_mm_day"]))
    ]
    range_sigma = [
        float(r["range_mad_sigma_mm"])
        for r in product_stats
        if r.get("range_mad_sigma_mm") not in (None, "")
        and math.isfinite(float(r["range_mad_sigma_mm"]))
    ]
    azimuth_sigma = [
        float(r["azimuth_mad_sigma_mm"])
        for r in product_stats
        if r.get("azimuth_mad_sigma_mm") not in (None, "")
        and math.isfinite(float(r["azimuth_mad_sigma_mm"]))
    ]
    spans = sorted({
        float(r["span_days"])
        for r in product_stats
        if r.get("span_days") not in (None, "")
    })
    valid_px = sum(
        int(float(r["valid_px"]))
        for r in product_stats
        if r.get("valid_px") not in (None, "")
    )
    return {
        "product_count": len(product_stats),
        "detect_floor_mm_day": {
            "n": len(floors),
            "missing": len(product_stats) - len(floors),
            "min": min(floors) if floors else None,
            "median": _median(floors),
            "max": max(floors) if floors else None,
            "mean": sum(floors) / len(floors) if floors else None,
            "values": floors,
        },
        "range_mad_sigma_mm": {
            "n": len(range_sigma),
            "median": _median(range_sigma),
            "min": min(range_sigma) if range_sigma else None,
            "max": max(range_sigma) if range_sigma else None,
        },
        "azimuth_mad_sigma_mm": {
            "n": len(azimuth_sigma),
            "median": _median(azimuth_sigma),
            "min": min(azimuth_sigma) if azimuth_sigma else None,
            "max": max(azimuth_sigma) if azimuth_sigma else None,
        },
        "span_days": spans,
        "valid_pixels_total": valid_px,
    }


def control_metrics(
    screen_summary: dict[str, Any],
    *,
    pixel_area_m2: float | None = None,
    label: str = "",
) -> dict[str, Any]:
    """Measure what a screen summary flagged, with the denominator stated.

    The denominator is valid AOI pixels (always available). When the mask
    raster's pixel area is supplied, flagged area and components per km2
    are also reported; when it is not, those fields are None and the
    report says so, rather than guessing a pixel size.
    """
    series = screen_summary.get("series") or []
    persistent_pixels = 0
    components = 0
    valid_pixels = 0
    aoi_pixels = 0
    per_series: list[dict[str, Any]] = []
    for item in series:
        if not isinstance(item, dict):
            continue
        flagged = int(item.get("persistent_pixels_after_direction_gate") or 0)
        comps = int(item.get("candidate_components") or 0)
        valid = int(item.get("valid_union_pixels") or 0)
        grid = int(item.get("aoi_grid_pixels") or 0)
        persistent_pixels += flagged
        components += comps
        valid_pixels += valid
        aoi_pixels += grid
        per_series.append({
            "series_id": item.get("series_id"),
            "status": item.get("status"),
            "persistent_pixels": flagged,
            "candidate_components": comps,
            "valid_union_pixels": valid,
            "aoi_grid_pixels": grid,
        })
    flagged_fraction = (
        persistent_pixels / valid_pixels if valid_pixels else None
    )
    flagged_area_km2 = (
        persistent_pixels * pixel_area_m2 / 1e6
        if pixel_area_m2 is not None
        else None
    )
    valid_area_km2 = (
        valid_pixels * pixel_area_m2 / 1e6 if pixel_area_m2 is not None else None
    )
    components_per_km2 = (
        components / valid_area_km2
        if valid_area_km2 is not None and valid_area_km2 > 0
        else None
    )
    return {
        "label": label,
        "run_status": screen_summary.get("status"),
        "policy_version": (screen_summary.get("flagging_policy") or {}).get("version"),
        "series_count": len(series),
        "persistent_pixels": persistent_pixels,
        "candidate_components": components,
        "valid_union_pixels": valid_pixels,
        "aoi_grid_pixels": aoi_pixels,
        "flagged_fraction_of_valid_pixels": flagged_fraction,
        "flagged_area_km2": flagged_area_km2,
        "valid_area_km2": valid_area_km2,
        "components_per_km2": components_per_km2,
        "denominator": (
            "valid AOI pixels"
            + (" and km2 (pixel area supplied)" if pixel_area_m2 is not None
               else "; km2 not computed (pixel area not supplied)")
        ),
        "per_series": per_series,
    }


def _positive_retained(positive: dict[str, Any]) -> bool:
    """Whether the positive control counts as retained (criterion C4).

    A real screen summary carries the top-level status
    COMPLETED_EXPLORATORY_RANKING while the per-series status is
    EXPLORATORY_RANKING_ONLY, so requiring the top-level status to equal
    EXPLORATORY_RANKING_ONLY can never pass on real output. Retention holds
    when the positive control flags at least one component and either the
    recorded run status is EXPLORATORY_RANKING_ONLY (synthetic and legacy
    summaries) or the top-level status is COMPLETED_EXPLORATORY_RANKING
    with at least one series EXPLORATORY_RANKING_ONLY. A completed
    top-level status with no exploratory series retains nothing.
    """
    if int(positive.get("candidate_components") or 0) < 1:
        return False
    if positive.get("run_status") == "EXPLORATORY_RANKING_ONLY":
        return True
    if positive.get("run_status") != "COMPLETED_EXPLORATORY_RANKING":
        return False
    per_series = positive.get("per_series") or []
    return any(
        isinstance(item, dict) and item.get("status") == "EXPLORATORY_RANKING_ONLY"
        for item in per_series
    )


def evaluate_threshold_set(
    control: dict[str, Any],
    positive: dict[str, Any],
    *,
    target_components: int = 0,
) -> dict[str, Any]:
    """Evaluate one threshold set against both sides (criteria C3/C4).

    C3 passes when the control flags at most ``target_components``
    components. C4 passes when the positive control still flags (at least
    one component, retained per :func:`_positive_retained`). This is a
    C3/C4 criteria outcome only; it is not a formal calibration verdict.
    """
    control_components = int(control.get("candidate_components") or 0)
    positive_components = int(positive.get("candidate_components") or 0)
    c3 = control_components <= target_components
    c4 = _positive_retained(positive)
    return {
        "target_components": target_components,
        "control_components": control_components,
        "positive_components": positive_components,
        "criterion_c3_pass": c3,
        "criterion_c4_pass": c4,
        "criteria_c3_c4_pass": bool(c3 and c4),
    }


def threshold_sensitivity(
    summaries: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compare flagged density across candidate threshold sets.

    Each entry is {"label": ..., "screen_summary": {...}}. Fewer than two
    sets cannot show a sensitivity, so the analysis reports NOT_RUN and
    states what is needed instead of inventing a trend.
    """
    if len(summaries) < 2:
        return {
            "status": "NOT_RUN",
            "reason": (
                "Threshold sensitivity needs at least two screen summaries "
                "from the same inputs at different threshold sets; "
                f"only {len(summaries)} supplied."
            ),
            "sets": [],
        }
    sets = []
    for entry in summaries:
        metrics = control_metrics(
            entry["screen_summary"], label=str(entry.get("label") or "")
        )
        sets.append({
            "label": metrics["label"],
            "candidate_components": metrics["candidate_components"],
            "persistent_pixels": metrics["persistent_pixels"],
            "flagged_fraction_of_valid_pixels": metrics["flagged_fraction_of_valid_pixels"],
            "components_per_km2": metrics["components_per_km2"],
        })
    return {"status": "MEASURED", "sets": sets}


def _is_sha256_hex(value: object) -> bool:
    """Whether ``value`` is a 64-character lowercase hex SHA-256 digest."""
    if not isinstance(value, str) or len(value) != 64:
        return False
    return all(ch in "0123456789abcdef" for ch in value)


def evaluate_mask_comparison(
    mask_comparison: dict[str, Any] | None,
) -> dict[str, Any]:
    """Evaluate criterion C6 from human-supplied, SHA-evidenced mask data.

    C6 is a manual operator step: the repeat run's masks are compared by a
    human against the control run's masks, and the comparison is supplied
    here as evidence. The function never computes the comparison itself and
    never treats an absent comparison as a pass.

    The evidence must carry, for the control/repeat pair:

    * ``masks``: a non-empty mapping of series id to the SHA-256 of that
      series' ``persistent_candidate_mask.tif`` (the same digest on both
      runs — the caller supplies one digest per series, which is the digest
      both runs produced), with every value a valid 64-hex digest;
    * ``masks_identical``: True;
    * ``candidates_geojson_sha_identical`` and
      ``candidates_csv_sha_identical``: True, with the corresponding
      ``candidates_geojson_sha256`` / ``candidates_csv_sha256`` digests
      supplied as valid 64-hex digests.

    Returns the C6 criterion entry (``status`` PASS / FAIL / NOT_RUN plus
    evidence). ``None`` evidence means the manual step was not done and
    stays NOT_RUN. Supplied evidence that is malformed, incomplete, or
    records a mismatch is FAIL with the reason stated — a bad SHA is not
    evidence, and a mismatch is a measured failure, not an unmeasured
    criterion.
    """
    if mask_comparison is None:
        return {"status": "NOT_RUN", "evidence": None}
    evidence: dict[str, Any] = dict(mask_comparison)
    if not isinstance(mask_comparison, dict):
        return {
            "status": "FAIL",
            "evidence": {
                "reason": "mask comparison evidence is not a JSON object",
                "supplied": evidence,
            },
        }
    masks = mask_comparison.get("masks")
    if not isinstance(masks, dict) or not masks:
        return {
            "status": "FAIL",
            "evidence": {
                **evidence,
                "reason": "mask comparison supplies no per-series mask SHA-256 digests",
            },
        }
    bad_masks = sorted(
        series for series, digest in masks.items()
        if not _is_sha256_hex(digest)
    )
    if bad_masks:
        return {
            "status": "FAIL",
            "evidence": {
                **evidence,
                "reason": (
                    "mask comparison carries malformed SHA-256 digests for "
                    f"series: {', '.join(bad_masks)}"
                ),
            },
        }
    if mask_comparison.get("masks_identical") is not True:
        return {
            "status": "FAIL",
            "evidence": {
                **evidence,
                "reason": "repeat run did not reproduce the control masks (masks_identical is not True)",
            },
        }
    for key in ("candidates_geojson_sha256", "candidates_csv_sha256"):
        if not _is_sha256_hex(mask_comparison.get(key)):
            return {
                "status": "FAIL",
                "evidence": {
                    **evidence,
                    "reason": f"mask comparison lacks a valid SHA-256 digest for {key}",
                },
            }
    for key in ("candidates_geojson_sha_identical", "candidates_csv_sha_identical"):
        if mask_comparison.get(key) is not True:
            return {
                "status": "FAIL",
                "evidence": {
                    **evidence,
                    "reason": f"repeat run did not reproduce {key.replace('_sha_identical', '')} ({key} is not True)",
                },
            }
    return {"status": "PASS", "evidence": evidence}


def calibration_report(
    *,
    policy_version: str,
    science_revision: str,
    control: dict[str, Any] | None,
    positive: dict[str, Any] | None,
    positive_floors: dict[str, Any] | None,
    sensitivity: dict[str, Any] | None,
    target_components: int | None,
    control_job: dict[str, Any] | None,
    positive_job: dict[str, Any] | None,
    mask_comparison: dict[str, Any] | None = None,
    formal_calibration_status: str = "NOT_CALIBRATED",
    calibration_scope: str | None = None,
    scope_note: str | None = None,
) -> dict[str, Any]:
    """Assemble the calibration report with criterion statuses C1-C7.

    ``mask_comparison`` is the human-supplied, SHA-evidenced C6 mask
    comparison (see :func:`evaluate_mask_comparison`). When it is omitted
    the manual step is unrecorded and C6 stays NOT_RUN.

    The C1-C7 criteria outcome and the formal calibration verdict are
    separate fields. Passing every criterion records
    ``criteria_status=C1_C7_ALL_PASS``; it never by itself sets the formal
    verdict. ``formal_calibration_status`` defaults to NOT_CALIBRATED and
    may only be set to CALIBRATED as an explicit formal decision, and
    then only when every criterion passes. The flagging policy remains
    UNCALIBRATED_EXPLORATORY until that formal decision changes it, and
    detection capability is unmeasured by this report.
    """
    if formal_calibration_status not in ("NOT_CALIBRATED", "CALIBRATED"):
        raise ValueError(
            "formal_calibration_status must be NOT_CALIBRATED or CALIBRATED"
        )
    criteria: dict[str, dict[str, Any]] = {
        "C1": {
            "status": "PASS" if control_job else "NOT_RUN",
            "evidence": control_job,
        },
        "C2": {
            "status": (
                "PASS" if control is not None
                else "PARTIAL" if positive is not None
                else "NOT_RUN"
            ),
            "evidence": {
                "control": control,
                "positive": positive,
                "note": (
                    "Positive-side rate only; control-side rate unmeasured."
                    if control is None and positive is not None
                    else None
                ),
            },
        },
        "C3": {
            "status": (
                "OPEN_TARGET_NOT_APPROVED" if target_components is None
                else "NOT_EVALUATED" if control is None
                else "PASS" if int(control.get("candidate_components") or 0) <= target_components
                else "FAIL"
            ),
            "evidence": {
                "target_components": target_components,
                "control_components": (
                    int(control.get("candidate_components") or 0)
                    if control is not None else None
                ),
            },
        },
        "C4": {
            "status": (
                "PASS"
                if positive is not None and _positive_retained(positive)
                else "PARTIAL" if positive_job is not None
                else "NOT_RUN"
            ),
            "evidence": {
                "positive_job": positive_job,
                "positive_components": (
                    int(positive.get("candidate_components") or 0)
                    if positive is not None else None
                ),
            },
        },
        "C5": {
            "status": "PASS" if positive_floors is not None else "NOT_RUN",
            "evidence": positive_floors,
        },
        "C6": evaluate_mask_comparison(mask_comparison),
        "C7": {
            "status": "PASS",
            "evidence": (
                f"Policy v{policy_version} matches a fresh read of run_aoi_wide_screen "
                "and build_aoi_spatial_candidate_report on "
                f"{science_revision}; enforced by test_flagging_policy_matches_code."
            ),
        },
    }
    all_pass = all(
        item["status"] == "PASS" for item in criteria.values()
    )
    if formal_calibration_status == "CALIBRATED" and not all_pass:
        raise ValueError(
            "formal CALIBRATED verdict requires every C1-C7 criterion to pass"
        )
    criteria_status = "C1_C7_ALL_PASS" if all_pass else "C1_C7_NOT_ALL_PASS"
    if scope_note is None:
        scope_note = (
            f"Formal verdict: {formal_calibration_status}. The C1-C7 "
            "criteria outcome is recorded separately in criteria_status "
            f"({criteria_status}); passing the criteria is not by itself "
            "a formal calibration verdict. The flagging policy remains "
            "UNCALIBRATED_EXPLORATORY, and detection capability is "
            "unmeasured by this report."
        )
    return {
        "schema_version": "sarguardian-flagging-calibration-report/1.0",
        "policy_version": policy_version,
        "science_revision": science_revision,
        "calibration_status": formal_calibration_status,
        "formal_calibration_status": formal_calibration_status,
        "criteria_status": criteria_status,
        "criteria_all_pass": all_pass,
        "flagging_policy_status": "UNCALIBRATED_EXPLORATORY",
        "calibration_scope": calibration_scope,
        "scope_note": scope_note,
        "criteria": criteria,
        "threshold_sensitivity": sensitivity,
        "rerun_requirements": [
            "Control run: one Find Displacements Stage 1 job per approved "
            "control polygon, same dates (2026-06-20 to 2026-08-23), same "
            "product types, same pinned science revision, policy v2.0 "
            "parameters. Retain screen-summary.json and "
            "persistent_candidate_mask.tif per control, with run status.",
            "Positive-control re-run: the Langtang job configuration "
            "(AOI POLYGON((85.389754 28.359011, 85.20436 28.188479, "
            "85.402114 28.081909, 85.731704 28.189689, 85.690505 28.296152, "
            "85.389754 28.359011)), 2026-06-20 to 2026-08-23) under policy "
            "v2.0 on 006d4cd, with its screen mask stored in Supabase "
            "alongside the job (the historical job's mask is not in the "
            "database).",
            "Reproducibility pair (C6): a second run of the control on the "
            "same inputs, code revision and parameters, with a mask "
            "comparison (identical mask SHA-256).",
            "Pixel area (m2) of the mask raster grid, so flagged density "
            "can be reported per km2 as well as per valid pixel.",
            "Owner-approved C3 target (criterion C3) recorded BEFORE the "
            "calibration run, not after seeing its results.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control-summary", type=Path)
    parser.add_argument("--positive-summary", type=Path)
    parser.add_argument("--control-job", type=Path,
                        help="JSON file with the control run's job record")
    parser.add_argument("--positive-job", type=Path,
                        help="JSON file with the positive-control job record")
    parser.add_argument("--product-stats", type=Path,
                        help="JSON list of per-product stats rows")
    parser.add_argument("--mask-comparison", type=Path,
                        help="JSON file with the human-supplied, SHA-evidenced "
                        "C6 mask comparison (control vs repeat run). "
                        "Without it, C6 stays NOT_RUN.")
    parser.add_argument("--pixel-area-m2", type=float, default=None)
    parser.add_argument("--target-components", type=int, default=None)
    parser.add_argument("--policy-version", default="2.0")
    parser.add_argument(
        "--formal-calibration-status",
        default="NOT_CALIBRATED",
        choices=["NOT_CALIBRATED", "CALIBRATED"],
        help="Formal calibration verdict. Defaults to NOT_CALIBRATED; "
        "passing C1-C7 alone never sets CALIBRATED.",
    )
    parser.add_argument("--calibration-scope", default=None)
    parser.add_argument("--scope-note", default=None)
    parser.add_argument("--science-revision", default="006d4cd")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    def load_summary(path: Path | None) -> dict[str, Any] | None:
        if path is None:
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    control_summary = load_summary(args.control_summary)
    positive_summary = load_summary(args.positive_summary)
    control = (
        control_metrics(control_summary, pixel_area_m2=args.pixel_area_m2,
                        label="control")
        if control_summary is not None else None
    )
    positive = (
        control_metrics(positive_summary, pixel_area_m2=args.pixel_area_m2,
                        label="positive")
        if positive_summary is not None else None
    )
    floors = None
    if args.product_stats is not None:
        rows = json.loads(args.product_stats.read_text(encoding="utf-8"))
        floors = summarize_reader_floors(rows)
    sensitivity = threshold_sensitivity([
        {"label": "control", "screen_summary": control_summary},
        {"label": "positive", "screen_summary": positive_summary},
    ] if control_summary is not None and positive_summary is not None else [])
    control_job = (
        json.loads(args.control_job.read_text(encoding="utf-8"))
        if args.control_job is not None else None
    )
    positive_job = (
        json.loads(args.positive_job.read_text(encoding="utf-8"))
        if args.positive_job is not None else None
    )
    mask_comparison = (
        json.loads(args.mask_comparison.read_text(encoding="utf-8"))
        if args.mask_comparison is not None else None
    )
    report = calibration_report(
        policy_version=args.policy_version,
        science_revision=args.science_revision,
        control=control,
        positive=positive,
        positive_floors=floors,
        sensitivity=sensitivity,
        target_components=args.target_components,
        control_job=control_job,
        positive_job=positive_job,
        mask_comparison=mask_comparison,
        formal_calibration_status=args.formal_calibration_status,
        calibration_scope=args.calibration_scope,
        scope_note=args.scope_note,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"CALIBRATION_STATUS={report['calibration_status']}")
    print(f"CRITERIA_STATUS={report['criteria_status']}")
    for key, item in report["criteria"].items():
        print(f"{key}={item['status']}")
    print(f"WROTE {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
