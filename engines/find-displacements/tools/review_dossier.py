#!/usr/bin/env python3
"""D6 evidence dossier assembler + D7 human-review record (MD Part 9).

Minimal auditable review workflow, wired to real candidate records: a
dossier is assembled from a run's retained artifacts (stage2-result.json,
candidates.geojson, screen-summary.json, aoi-run-summary.json) for one
candidate, and a review record tracks that candidate through the MD review
states. Nothing here is a dashboard UI and nothing here ranks candidates:
the dossier's ranking explanation is the honest label — the list is Stage 1
component-size order within each series block, NOT a priority order.

Review states (MD Part 9):
    NEW -> QUEUED -> UNDER_REVIEW -> NEEDS_MORE_DATA -> ESCALATED -> CLOSED
with NEEDS_MORE_DATA and ESCALATED able to return to UNDER_REVIEW.
CLOSED is terminal. Every transition is recorded with a UTC timestamp, a
reviewer name, and a note; an invalid transition raises ValueError and
records nothing.

A candidate being presented in a dashboard does not establish that a real
expert received, reviewed or acted upon it. This module records only what
happened: a dossier assembled, a review state entered, a decision noted.
It never claims a preparedness impact or a prevented disaster.

Usage:
    python -m tools.review_dossier assemble \\
        --stage2 <stage2-result.json> --candidates <candidates.geojson> \\
        --candidate-id <candidate_id> --out dossier.json \\
        [--screen-summary <screen-summary.json>] [--run-summary <aoi-run-summary.json>]
    python -m tools.review_dossier review \\
        --record <review-record.json> --to UNDER_REVIEW \\
        --reviewer "Reviewer Name" --note "..."
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = "sarguardian-evidence-dossier/1.0"
REVIEW_SCHEMA_VERSION = "sarguardian-review-record/1.0"
GEOMETRY_CRS = "EPSG:4326 (WGS84 longitude/latitude, Stage 2 contract v1.1)"

REVIEW_STATES = ("NEW", "QUEUED", "UNDER_REVIEW", "NEEDS_MORE_DATA", "ESCALATED", "CLOSED")

ALLOWED_TRANSITIONS = {
    "NEW": {"QUEUED"},
    "QUEUED": {"UNDER_REVIEW"},
    "UNDER_REVIEW": {"NEEDS_MORE_DATA", "ESCALATED", "CLOSED"},
    "NEEDS_MORE_DATA": {"UNDER_REVIEW", "ESCALATED"},
    "ESCALATED": {"UNDER_REVIEW", "CLOSED"},
    "CLOSED": set(),
}

# The honest ranking explanation, carried in every dossier. The list order
# is size order, not priority; velocities are attached per candidate but play
# no part in the order. A run-specific note (from the run summary's
# candidate_list_order, when the run was aggregated with it) replaces the
# generic sentence; the meaning is the same.
RANKING_EXPLANATION_GENERIC = (
    "Candidates are listed in Stage 1 component-size order within each "
    "series block (largest first). This order is NOT a priority order. "
    "Velocities are shown per candidate but play no part in the order."
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _series_id_from_key(series_key):
    if not series_key or len(series_key) < 7:
        return None
    return (
        f"GOFF_{series_key[0]}_{series_key[6]}_{series_key[2]}{series_key[1]}"
        f"_F{series_key[3]}_BW{series_key[4]}_{series_key[5]}"
    )


def _pool(pairs):
    """Stage 2 pooled rate for one series entry (MEASURED/BELOW_FLOOR, finite SE > 0)."""
    import math

    usable = []
    for pair in pairs or []:
        if pair.get("status") not in {"MEASURED", "BELOW_FLOOR"}:
            continue
        rate = pair.get("interval_rate_mm_day")
        se = pair.get("interval_rate_standard_error_mm_day")
        if rate is None or se is None:
            continue
        try:
            rate = float(rate)
            se = float(se)
        except (TypeError, ValueError):
            continue
        if not (math.isfinite(rate) and math.isfinite(se)) or se <= 0:
            continue
        usable.append((rate, se))
    if not usable:
        return None
    weights = [1.0 / (se * se) for _, se in usable]
    total = sum(weights)
    rate = sum(w * r for w, (r, _) in zip(weights, usable)) / total
    se = math.sqrt(1.0 / total)
    return {"rate_mm_day": rate, "standard_error_mm_day": se,
            "ci_95pct_mm_day": [rate - 1.96 * se, rate + 1.96 * se],
            "usable_pair_count": len(usable)}


def _pair_record(pair):
    return {
        "product_id": pair.get("product_id"),
        "granule_name": pair.get("granule_name"),
        "reference_date": pair.get("reference_date"),
        "secondary_date": pair.get("secondary_date"),
        "span_days": pair.get("span_days"),
        "source_sha256": pair.get("source_sha256"),
        "status": pair.get("status"),
        "interval_rate_mm_day": pair.get("interval_rate_mm_day"),
        "interval_rate_standard_error_mm_day": pair.get(
            "interval_rate_standard_error_mm_day"
        ),
        "reader_detect_floor_mm_day": pair.get("reader_detect_floor_mm_day"),
        "inside_pixels": pair.get("inside_pixels"),
        "background_pixels": pair.get("background_pixels"),
        "availability_date": None,
        "availability_note": (
            "Availability date is not recorded in stage2-result.json; "
            "see the run artifact manifest for product availability."
        ),
    }


def _series_record(entry, family):
    pooled = _pool(entry.get("pairs", []))
    return {
        "family": family,
        "series_id": _series_id_from_key(entry.get("series_key")),
        "series_key": entry.get("series_key"),
        "estimator": entry.get("estimator"),
        "status": entry.get("status"),
        "pooled": pooled,
        "pooled_units": "mm/day" if pooled else None,
        "pairs": [_pair_record(p) for p in entry.get("pairs", [])],
    }


def assemble_dossier(stage2_path, candidates_path, candidate_id,
                     screen_summary_path=None, run_summary_path=None,
                     validation_links=None, candidate_list_order=None):
    """Assemble the MD Part 9 minimum evidence record for one candidate.

    Inputs are retained run artifacts; nothing is invented. Fields the
    artifacts do not carry (per-product availability dates, a workflow run
    ID when no run summary is supplied, validation links when none are
    supplied) are null with a note saying so, never filled in.
    """
    stage2 = _load_json(stage2_path)
    geojson = _load_json(candidates_path)
    screen = _load_json(screen_summary_path) if screen_summary_path else None
    run_summary = _load_json(run_summary_path) if run_summary_path else None

    polygon = next(
        (p for p in stage2.get("polygons", [])
         if p.get("candidate_id") == candidate_id),
        None,
    )
    if polygon is None:
        raise ValueError(
            f"candidate {candidate_id!r} not found in {stage2_path}"
        )
    screen_props = next(
        (
            f.get("properties", {})
            for f in geojson.get("features", [])
            if f.get("properties", {}).get("candidate_id") == candidate_id
        ),
        {},
    )
    home_id = polygon.get("series_id")
    home_entry = None
    for entry in polygon.get("goff", []):
        if _series_id_from_key(entry.get("series_key")) == home_id:
            home_entry = entry
            break
    home_pooled = _pool(home_entry.get("pairs", [])) if home_entry else None

    if candidate_list_order is None and run_summary is not None:
        candidate_list_order = run_summary.get("candidate_list_order")
    ranking_note = RANKING_EXPLANATION_GENERIC
    if isinstance(candidate_list_order, dict) and candidate_list_order.get("note"):
        ranking_note = candidate_list_order["note"]

    observability = None
    observability_derived = False
    if isinstance(screen, dict):
        observability = screen.get("observability")
        if observability is None:
            # Screen summaries written before PR #32 (e.g. FD-23) carry no
            # observability field. Derive it with the same pure function
            # the pipeline uses, and say so; never invent a state.
            try:
                from tools.observability import derive_observability_state

                observability = derive_observability_state(screen)
                observability_derived = True
            except Exception:
                observability = None
    run_id = None
    if isinstance(run_summary, dict):
        run_id = run_summary.get("run_id")

    return {
        "schema_version": SCHEMA_VERSION,
        "candidate_id": candidate_id,
        "run_id": run_id,
        "originating_job_id": stage2.get("originating_job_id"),
        "geometry": polygon.get("flagged_geometry"),
        "geometry_crs": GEOMETRY_CRS,
        "area_km2": screen_props.get("area_km2_approx"),
        "area_source": (
            "candidates.geojson area_km2_approx"
            if screen_props.get("area_km2_approx") is not None
            else "not recorded in the retained artifacts"
        ),
        "pixels_approx": screen_props.get("pixels_approx"),
        "flagging_policy_version": polygon.get("flagging_policy_version")
        or stage2.get("flagging_policy_version"),
        "stage2_contract_version": stage2.get("contract_version"),
        "stage2_status": stage2.get("status"),
        "science_revision": stage2.get("science_revision"),
        "workflow_run_id": run_id,
        "workflow_run_id_note": (
            None
            if run_id is not None
            else "No run summary was supplied, so no workflow run ID is recorded."
        ),
        "products": {
            "goff": [_series_record(e, "GOFF") for e in polygon.get("goff", [])],
            "gunw": [_series_record(e, "GUNW") for e in polygon.get("gunw", [])],
        },
        "measurements": {
            "home_series": home_id,
            "home_pooled": home_pooled,
            "home_pooled_units": "mm/day" if home_pooled else None,
            "units": "mm/day for rates; mm for per-pair medians where recorded",
            "status": polygon.get("status"),
        },
        "pair_count_and_persistence": {
            "pairs_with_candidate": screen_props.get("pairs_with_candidate"),
            "pair_persistence_median": screen_props.get("pair_persistence_median"),
            "pair_persistence_max": screen_props.get("pair_persistence_max"),
            "mean_cross_pair_directional_coherence": screen_props.get(
                "mean_cross_pair_directional_coherence"
            ),
            "usable_home_pairs": home_pooled["usable_pair_count"] if home_pooled else 0,
        },
        "detection_floors": {
            "note": (
                "Per-pair reader detect floors (mm/day) are recorded on each "
                "pair record as reader_detect_floor_mm_day. A rate below its "
                "pair floor is reported as BELOW_FLOOR with its uncertainty, "
                "not as zero and not hidden."
            ),
            "home_series_floors_mm_day": [
                p.get("reader_detect_floor_mm_day")
                for p in (home_entry.get("pairs", []) if home_entry else [])
            ],
        },
        "ranking_explanation": {
            "order": (
                "Stage 1 component-size order within each series block "
                "(largest first)"
            ),
            "is_priority_order": False,
            "note": ranking_note,
            "statement": (
                "The candidate list is size order, not priority. No rank, "
                "score, priority, or risk probability is recorded for this "
                "candidate anywhere in the system."
            ),
        },
        "data_quality_and_observability": {
            "observability": observability,
            "observability_derived": observability_derived,
            "observability_derived_note": (
                "Derived here with tools.observability.derive_observability_state "
                "because this screen summary predates the observability field "
                "(PR #32); same function the pipeline uses."
                if observability_derived
                else None
            ),
            "screen_status": screen.get("status") if isinstance(screen, dict) else None,
            "stage2_status": stage2.get("status"),
            "stage2_warnings": stage2.get("warnings", []),
            "rejected_products": stage2.get("rejected_products", []),
        },
        "validation_links": list(validation_links or []),
        "validation_links_note": (
            None
            if validation_links
            else "No independent validation links were supplied with this dossier."
        ),
        "limitations": list(stage2.get("limits", [])),
        "mask_rasters": polygon.get("mask_rasters", []),
        "review_status": "NEW",
        "review_record": None,
        "assembled_at_utc": _utc_now_iso(),
        "sources": {
            "stage2_result": str(stage2_path),
            "candidates_geojson": str(candidates_path),
            "screen_summary": str(screen_summary_path) if screen_summary_path else None,
            "run_summary": str(run_summary_path) if run_summary_path else None,
        },
    }


# ---------------------------------------------------------------- D7 review record

def new_review_record(candidate_id, run_id=None, reviewer=None, note=None,
                      at_utc=None):
    """Create a review record in state NEW for one candidate."""
    stamp = at_utc or _utc_now_iso()
    return {
        "schema_version": REVIEW_SCHEMA_VERSION,
        "candidate_id": candidate_id,
        "run_id": run_id,
        "state": "NEW",
        "history": [
            {
                "state": "NEW",
                "at_utc": stamp,
                "reviewer": reviewer,
                "note": note or "Review record created.",
            }
        ],
    }


def transition(record, to_state, reviewer, note, at_utc=None):
    """Move a review record to a new state, validating the transition.

    Returns the updated record (the input dict is modified in place and also
    returned). Raises ValueError on an unknown state, an unallowed
    transition, or a missing reviewer/note, and records nothing in that case.
    """
    if to_state not in REVIEW_STATES:
        raise ValueError(f"unknown review state: {to_state!r}")
    current = record.get("state")
    if current not in REVIEW_STATES:
        raise ValueError(f"record is in unknown review state: {current!r}")
    if to_state not in ALLOWED_TRANSITIONS[current]:
        raise ValueError(
            f"review transition not allowed: {current} -> {to_state}; "
            f"allowed from {current}: {sorted(ALLOWED_TRANSITIONS[current]) or 'none (terminal)'}"
        )
    if not reviewer or not str(reviewer).strip():
        raise ValueError("a reviewer name is required for every transition")
    if note is None or not str(note).strip():
        raise ValueError("a note is required for every transition")
    record["state"] = to_state
    record["history"].append(
        {
            "state": to_state,
            "at_utc": at_utc or _utc_now_iso(),
            "reviewer": reviewer,
            "note": note,
        }
    )
    return record


def save_review_record(path, record):
    Path(path).write_text(
        json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return record


def load_review_record(path):
    record = _load_json(path)
    if record.get("schema_version") != REVIEW_SCHEMA_VERSION:
        raise ValueError(
            f"not a {REVIEW_SCHEMA_VERSION} review record: {path}"
        )
    if record.get("state") not in REVIEW_STATES:
        raise ValueError(f"review record in unknown state: {record.get('state')!r}")
    if not isinstance(record.get("history"), list) or not record["history"]:
        raise ValueError("review record has no history")
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    assemble = sub.add_parser("assemble", help="assemble a D6 evidence dossier")
    assemble.add_argument("--stage2", required=True)
    assemble.add_argument("--candidates", required=True)
    assemble.add_argument("--candidate-id", required=True)
    assemble.add_argument("--screen-summary")
    assemble.add_argument("--run-summary")
    assemble.add_argument("--validation-link", action="append", default=[])
    assemble.add_argument("--out", required=True)

    review = sub.add_parser("review", help="transition a D7 review record")
    review.add_argument("--record", required=True,
                        help="review-record.json (created if missing, in state NEW)")
    review.add_argument("--candidate-id",
                        help="required when creating a new record")
    review.add_argument("--run-id")
    review.add_argument("--to", required=True, choices=list(REVIEW_STATES))
    review.add_argument("--reviewer", required=True)
    review.add_argument("--note", required=True)

    args = parser.parse_args()
    if args.command == "assemble":
        dossier = assemble_dossier(
            args.stage2,
            args.candidates,
            args.candidate_id,
            screen_summary_path=args.screen_summary,
            run_summary_path=args.run_summary,
            validation_links=args.validation_link,
        )
        Path(args.out).write_text(
            json.dumps(dossier, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"dossier for {args.candidate_id}: review_status=NEW")
        print(f"wrote {args.out}")
        return 0
    record_path = Path(args.record)
    if record_path.exists():
        record = load_review_record(record_path)
    else:
        if not args.candidate_id:
            raise SystemExit(
                "creating a new review record requires --candidate-id"
            )
        record = new_review_record(args.candidate_id, run_id=args.run_id)
    transition(record, args.to, reviewer=args.reviewer, note=args.note)
    save_review_record(record_path, record)
    print(f"{record['candidate_id']}: state={record['state']}")
    print(f"wrote {record_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
