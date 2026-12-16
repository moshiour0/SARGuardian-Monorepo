"""Stage 2: flagged-only velocity measurement.

Flagging policy v2.0 governs Stage 1 flagging. This module implements
the Stage 2 contract v1.1 (STAGE2_CONTRACT_VERSION below), which is
versioned separately from the flagging policy.

Stage 1 finds displacements across the whole AOI and flags persistent
candidates. Stage 2 takes a flagged polygon as its input, restricts a
dense time series to that polygon, and returns velocity and uncertainty
for the flagged area alone. It never measures AOI-wide.

Rules this module enforces, not just documents:
  * Pixels outside the flagged polygon contribute nothing. Every
    statistic is computed on (mask & valid) only, and the mask raster is
    written out with its SHA-256 recorded, so the restriction is auditable.
  * Measurements are relative: the inside-polygon median minus the
    same-pair AOI-background median (valid AOI pixels outside the
    polygon). InSAR measures displacement relative to a reference, and
    the per-product arbitrary offset cancels in the difference. The raw
    inside median is recorded alongside, so the correction is auditable.
  * GUNW and GOFF are never averaged into one number. GUNW LOS OLS rates
    and GOFF interval rates are reported as what they are, in their own
    units, in separate sections.
  * Uncertainty is mandatory. A velocity without a computable uncertainty
    is WITHHELD, never reported bare. The point estimate is kept only as
    a labelled withheld diagnostic.
  * Inverse-velocity (failure-time) analysis is WITHHELD (see
    INVERSE_VELOCITY_DECISION). Stage 2 measures velocity; it does not
    forecast failure time.
  * Limits are stated in every output: no 3-D displacement; GOFF range
    and azimuth are offset components; the detect_floor reader values are
    per-pair detection context, not a Stage 2 threshold.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.warp import transform_geom

STAGE2_SCHEMA = "sarguardian-find-displacements-stage2-flagged-velocity/1.0"
# 1.1: the input contract widened from single-ring polygons to Polygon
# with interior rings and MultiPolygon (Stage-2 multi-ring geometry fix).
# A multipolygon candidate keeps one candidate_id and one measurement
# over its union; interior rings are holes. The measurement itself is
# unchanged: same mask rule, same estimator, same uncertainty.
STAGE2_CONTRACT_VERSION = "1.1"

INVERSE_VELOCITY_DECISION = {
    "status": "WITHHELD",
    "component": "inverse_velocity",
    "reason": (
        "Inverse-velocity (failure-time) analysis exists in the science "
        "tree (science/nisar-core/src/inverse_velocity.py) and is "
        "currently withheld there: its analyse_block withholds a "
        "failure-time forecast without sufficient pre-failure "
        "acceleration evidence. The Langtang event has already occurred "
        "(26 August 2026), so a failure-time forecast is not the question "
        "Stage 2 answers. Stage 2 measures velocity and uncertainty only. "
        "Revisit only with an explicit owner decision and a pre-registered "
        "acceleration criterion."
    ),
}

STAGE2_LIMITS = [
    "No three-dimensional displacement: GOFF range and along-track values "
    "are offset components, and GUNW LOS is a single line-of-sight "
    "component. No 3-D vector is inferred.",
    "GOFF and GUNW velocities are reported separately, in their own "
    "meanings and units, and are never averaged into a single number.",
    "Per-pair reader detect_floor values are detection context, not a "
    "Stage 2 threshold; a rate below its pair floor is reported as "
    "BELOW_FLOOR with its uncertainty, not as zero and not hidden.",
    "The AOI-background reference is the median of valid AOI pixels "
    "outside the flagged polygon for the same pair. It is not "
    "independently verified stable ground.",
    "A velocity without a computable uncertainty is withheld, never "
    "reported bare.",
]

MIN_INSIDE_PIXELS = 10
MIN_BACKGROUND_PIXELS = 100

_GRANULE_ID = re.compile(
    r"NISAR_L2_(?P<processing>PR|UR|OD)_"
    r"(?P<family>GUNW|GOFF)_(?P<granule>\d{3})_"
    r"(?P<track>\d{3})_(?P<direction>[AD])_(?P<frame>\d{3})_"
    r"(?P<subswath>\d{3})_(?P<bandwidth>\d{4})_(?P<polarization>[A-Z]{2})_"
    r"(?P<ref>\d{8})T\d{6}_\d{8}T\d{6}_"
    r"(?P<sec>\d{8})T\d{6}_\d{8}T\d{6}_"
    r"(?P<crid>[PX]\d{5})_"
)


def _ensure_science_path() -> None:
    """Make the promoted science modules importable.

    CI provides them on PYTHONPATH (the 006d4cd snapshot src). Locally,
    fall back to the promoted live tree science/nisar-core/src, which is
    byte-identical to that snapshot at 006d4cd. An already-importable
    timeseries is never shadowed.
    """
    try:
        import timeseries  # noqa: F401
        return
    except ImportError:
        pass
    science_src = Path(__file__).resolve().parents[3] / "science" / "nisar-core" / "src"
    if str(science_src) not in sys.path:
        sys.path.insert(0, str(science_src))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _clean_ring(ring: Any) -> list[list[float]]:
    """Validate one ring: at least four positions, explicitly closed,
    every coordinate a finite WGS84 lon/lat pair. Returns the cleaned
    ring as [lon, lat] pairs. Raises ValueError with a machine-readable
    code. A closed ring is a validity check, not a geometry limitation.
    """
    if not isinstance(ring, list) or len(ring) < 4:
        raise ValueError("FLAGGED_POLYGON_RING_TOO_SHORT")
    if ring[0] != ring[-1]:
        raise ValueError("FLAGGED_POLYGON_RING_MUST_BE_CLOSED")
    cleaned: list[list[float]] = []
    for point in ring:
        if not isinstance(point, (list, tuple)) or len(point) != 2:
            raise ValueError("FLAGGED_POLYGON_COORDINATE_MALFORMED")
        try:
            lon, lat = float(point[0]), float(point[1])
        except (TypeError, ValueError):
            raise ValueError("FLAGGED_POLYGON_COORDINATE_MALFORMED")
        if not (math.isfinite(lon) and math.isfinite(lat)
                and -180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError("FLAGGED_POLYGON_COORDINATE_OUTSIDE_WGS84")
        cleaned.append([lon, lat])
    return cleaned


def _spherical_ring_area_km2(ring: list[list[float]]) -> float:
    """Spherical area of one ring in km2, same formula as
    apps/api/science_adapter/geometry.py: |sum(dlon * (sin(lat_a) +
    sin(lat_b)))| * R^2 / 2. Always non-negative; the caller subtracts
    interior rings from their exterior ring.
    """
    total = math.fsum(
        math.radians(b[0] - a[0])
        * (math.sin(math.radians(a[1])) + math.sin(math.radians(b[1])))
        for a, b in zip(ring, ring[1:])
    )
    return abs(total) * 6_371_000 ** 2 / 2 / 1_000_000


def validate_flagged_polygon(geometry: dict[str, Any]) -> dict[str, Any]:
    """Validate a flagged polygon against the Stage 2 input contract.

    Accepts a GeoJSON Polygon (one exterior ring plus any number of
    interior rings, which are holes) or a MultiPolygon (any number of
    parts, each with its own rings). A multipolygon candidate keeps one
    candidate_id and one measurement over its union. Every ring must be
    explicitly closed with at least four positions, and every coordinate
    must be a finite WGS84 lon/lat pair. Returns the cleaned geometry
    plus its auditable shape — type, part count, ring count, interior
    ring count and spherical area in km2 — so the measurement records
    the geometry as received. Raises ValueError with a machine-readable
    code. (Contract 1.1: earlier versions accepted a single-ring
    Polygon only and raised FLAGGED_POLYGON_MUST_HAVE_EXACTLY_ONE_RING
    for anything else; that code is retired.)
    """
    if not isinstance(geometry, dict) or geometry.get("type") not in (
        "Polygon", "MultiPolygon",
    ):
        raise ValueError("FLAGGED_POLYGON_MUST_BE_POLYGON_OR_MULTIPOLYGON")
    coordinates = geometry.get("coordinates")
    if not isinstance(coordinates, list) or len(coordinates) == 0:
        raise ValueError("FLAGGED_POLYGON_HAS_NO_RINGS")
    parts = [coordinates] if geometry["type"] == "Polygon" else coordinates
    cleaned_parts: list[list[list[list[float]]]] = []
    for part in parts:
        if not isinstance(part, list) or len(part) == 0:
            raise ValueError("FLAGGED_POLYGON_HAS_NO_RINGS")
        cleaned_parts.append([_clean_ring(ring) for ring in part])
    area_km2 = math.fsum(
        _spherical_ring_area_km2(part[0])
        - math.fsum(_spherical_ring_area_km2(ring) for ring in part[1:])
        for part in cleaned_parts
    )
    return {
        "type": geometry["type"],
        "coordinates": (
            cleaned_parts[0] if geometry["type"] == "Polygon" else cleaned_parts
        ),
        "part_count": len(cleaned_parts),
        "ring_count": sum(len(part) for part in cleaned_parts),
        "interior_ring_count": sum(len(part) - 1 for part in cleaned_parts),
        "area_km2": area_km2,
    }


def _source_stem(value: Any) -> str:
    name = str(value or "")
    return name[:-3] if name.lower().endswith(".h5") else name


def _granule_identity(granule_name: str) -> dict[str, str] | None:
    match = _GRANULE_ID.search(str(granule_name or ""))
    if not match:
        return None
    result = match.groupdict()
    result["reference_date"] = result["ref"]
    result["secondary_date"] = result["sec"]
    return result


def _series_key(identity: dict[str, str]) -> tuple[str, ...]:
    """Series grouping identical to the Stage 1 screen: one interval is one pair."""
    return (
        identity["processing"], identity["track"], identity["direction"],
        identity["frame"], identity["bandwidth"], identity["polarization"],
        identity["crid"],
    )


def _read_raster(
    path: Path, product: dict[str, Any], family: str
) -> dict[str, Any]:
    """Read one export raster under the same provenance gates as Stage 1.

    Projected-metre CRS, AOI mask proven, common AOI lattice, source
    identity matching the granule, and the per-family band contract
    (GOFF: range/azimuth/correlation; GUNW: LOS/coherence). A raster that
    fails any gate is rejected, never silently used.
    """
    identity = _granule_identity(str(product.get("granule_name") or ""))
    if identity is None:
        raise ValueError("GRANULE_ID_UNPARSEABLE")
    with rasterio.open(path) as src:
        if src.crs is None or not src.crs.is_projected:
            raise ValueError("EXPORT_GRID_MUST_BE_PROJECTED")
        if str(src.crs.linear_units).lower() not in {"metre", "meter", "metres", "meters"}:
            raise ValueError("EXPORT_GRID_MUST_BE_PROJECTED_METRES")
        tags = src.tags()
        if str(tags.get("aoi_mask_applied", "")).lower() != "true":
            raise ValueError("EXPORT_AOI_MASK_PROVENANCE_MISSING")
        if tags.get("grid_policy") != "common_aoi_lattice":
            raise ValueError("EXPORT_GRID_IS_NOT_COMMON_AOI_LATTICE")
        if _source_stem(tags.get("source")) != _source_stem(product.get("granule_name")):
            raise ValueError("EXPORT_SOURCE_IDENTITY_MISMATCH")
        tagged_crid = str(tags.get("crid") or "").strip().upper()
        if tagged_crid and tagged_crid != identity["crid"]:
            raise ValueError("EXPORT_CRID_MISMATCH_EXPECTED_" + identity["crid"])
        nodata = src.nodata
        if family == "GOFF":
            if src.count < 3:
                raise ValueError("GOFF_EXPORT_NEEDS_THREE_BANDS")
            range_mm, azimuth_mm, corr = [
                src.read(i).astype(np.float32, copy=False) for i in (1, 2, 3)
            ]
            if nodata is not None and math.isfinite(float(nodata)):
                range_mm[range_mm == nodata] = np.nan
                azimuth_mm[azimuth_mm == nodata] = np.nan
                corr[corr == nodata] = np.nan
            corr_min = float(tags.get("correlation_min", "0.3"))
            valid = (
                np.isfinite(range_mm) & np.isfinite(azimuth_mm) & np.isfinite(corr)
                & (corr >= corr_min)
            )
            bands = {
                "range_mm": range_mm, "azimuth_mm": azimuth_mm,
                "correlation": corr, "correlation_min": corr_min,
            }
        else:
            if src.count < 2:
                raise ValueError("GUNW_EXPORT_NEEDS_TWO_BANDS")
            los_mm, coherence = [
                src.read(i).astype(np.float32, copy=False) for i in (1, 2)
            ]
            if nodata is not None and math.isfinite(float(nodata)):
                los_mm[los_mm == nodata] = np.nan
                coherence[coherence == nodata] = np.nan
            valid = (
                np.isfinite(los_mm) & np.isfinite(coherence) & (coherence >= 0.3)
            )
            bands = {"los_mm": los_mm, "coherence": coherence}
        return {
            "identity": identity, "series_key": _series_key(identity),
            "crs": src.crs, "transform": src.transform,
            "shape": (src.height, src.width),
            "source_sha256": sha256_file(path), "source_bytes": path.stat().st_size,
            "valid": valid, **bands,
        }


def _median_and_se(values: np.ndarray) -> tuple[float, float, float, int] | None:
    """Median and its standard error from finite values only.

    Robust sigma is 1.4826 * MAD; the standard error of the median is
    1.2533 * sigma / sqrt(n). Returns (median, se, sigma, n), or None
    when there are no finite values.
    """
    finite = np.asarray(values, dtype=np.float64)
    finite = finite[np.isfinite(finite)]
    n = int(finite.size)
    if n == 0:
        return None
    median = float(np.median(finite))
    sigma = float(1.4826 * np.median(np.abs(finite - median)))
    se = float(1.2533 * sigma / math.sqrt(n)) if n > 0 else float("nan")
    return median, se, sigma, n


def _relative_median(
    values: np.ndarray, inside: np.ndarray, background: np.ndarray
) -> dict[str, Any] | None:
    """Inside median minus same-pair background median, with uncertainty.

    Returns None when either side has too little support: the relative
    measurement is withheld rather than computed from an unstable side.
    """
    inside_n = int((inside).sum())
    background_n = int((background).sum())
    if inside_n < MIN_INSIDE_PIXELS:
        return {"status": "INSUFFICIENT_INSIDE_SUPPORT", "inside_pixels": inside_n}
    if background_n < MIN_BACKGROUND_PIXELS:
        return {"status": "WITHHELD_NO_BACKGROUND", "background_pixels": background_n}
    inner = _median_and_se(values[inside])
    outer = _median_and_se(values[background])
    if inner is None or outer is None:
        return {"status": "NO_FINITE_VALUES"}
    median, se, sigma, n = inner
    bg_median, bg_se, bg_sigma, bg_n = outer
    relative = median - bg_median
    relative_se = math.sqrt(se * se + bg_se * bg_se)
    return {
        "status": "MEASURED",
        "inside_median": median,
        "inside_standard_error": se,
        "inside_robust_sigma": sigma,
        "inside_pixels": n,
        "background_median": bg_median,
        "background_standard_error": bg_se,
        "background_robust_sigma": bg_sigma,
        "background_pixels": bg_n,
        "relative_median": relative,
        "relative_standard_error": relative_se,
    }


def _polygon_mask(
    geometry: dict[str, Any], crs: Any, transform: Any, shape: tuple[int, int]
) -> np.ndarray:
    """Rasterise a validated flagged geometry on the export grid.

    Interior rings are holes (excluded) and every part of a
    multipolygon is included, so the mask is the geometry's union.
    A single-ring Polygon rasterises exactly as before.
    """
    projected = transform_geom(
        "EPSG:4326", crs,
        {"type": geometry["type"], "coordinates": geometry["coordinates"]},
    )
    return geometry_mask(
        [projected], out_shape=shape, transform=transform, invert=True,
        all_touched=False,
    )


def _same_grid(first: dict[str, Any], other: dict[str, Any]) -> bool:
    return (
        first["crs"] == other["crs"] and first["shape"] == other["shape"]
        and np.allclose(
            tuple(first["transform"]), tuple(other["transform"]), rtol=0, atol=1e-7
        )
    )


def _measure_goff_series(
    items: list[dict[str, Any]],
    mask: np.ndarray,
    inside_aoi: np.ndarray,
    product_stats: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """GOFF interval rates inside the polygon, per pair plus a pooled rate."""
    pairs: list[dict[str, Any]] = []
    for item in items:
        row = item["row"]
        identity = item["identity"]
        try:
            ref_day = date.fromisoformat(identity["reference_date"][:10])
            sec_day = date.fromisoformat(identity["secondary_date"][:10])
            span_days = (sec_day - ref_day).days
        except (TypeError, ValueError):
            span_days = 0
        record: dict[str, Any] = {
            "product_id": row.get("id"),
            "granule_name": row.get("granule_name"),
            "reference_date": identity["reference_date"],
            "secondary_date": identity["secondary_date"],
            "span_days": span_days,
            "source_sha256": item["raster"]["source_sha256"],
        }
        stats = product_stats.get(str(row.get("id") or ""), {})
        record["reader_detect_floor_mm_day"] = stats.get("detect_floor_mm_day")
        if span_days <= 0:
            record["status"] = "INVALID_PAIR_DATES"
            pairs.append(record)
            continue
        inside = mask & item["raster"]["valid"]
        background = inside_aoi & (~mask) & item["raster"]["valid"]
        range_rel = _relative_median(item["raster"]["range_mm"], inside, background)
        azimuth_rel = _relative_median(item["raster"]["azimuth_mm"], inside, background)
        if range_rel.get("status") != "MEASURED" or azimuth_rel.get("status") != "MEASURED":
            record["status"] = range_rel.get("status") or azimuth_rel.get("status")
            record["detail"] = {"range": range_rel, "azimuth": azimuth_rel}
            pairs.append(record)
            continue
        rel_range = float(range_rel["relative_median"])
        rel_azimuth = float(azimuth_rel["relative_median"])
        se_range = float(range_rel["relative_standard_error"])
        se_azimuth = float(azimuth_rel["relative_standard_error"])
        magnitude = float(math.hypot(rel_range, rel_azimuth))
        if magnitude > 1e-9:
            se_magnitude = float(math.sqrt(
                (rel_range * se_range) ** 2 + (rel_azimuth * se_azimuth) ** 2
            ) / magnitude)
        else:
            se_magnitude = float(math.hypot(se_range, se_azimuth))
        rate = magnitude / span_days
        se_rate = se_magnitude / span_days
        floor = record["reader_detect_floor_mm_day"]
        record.update({
            "status": (
                "BELOW_FLOOR" if floor is not None and rate < float(floor)
                else "MEASURED"
            ),
            "inside_pixels": int(range_rel["inside_pixels"]),
            "background_pixels": int(range_rel["background_pixels"]),
            "relative_range_median_mm": rel_range,
            "relative_range_standard_error_mm": se_range,
            "relative_azimuth_median_mm": rel_azimuth,
            "relative_azimuth_standard_error_mm": se_azimuth,
            "relative_magnitude_mm": magnitude,
            "relative_magnitude_standard_error_mm": se_magnitude,
            "interval_rate_mm_day": rate,
            "interval_rate_standard_error_mm_day": se_rate,
            "interval_rate_95pct_ci_mm_day": [rate - 1.96 * se_rate, rate + 1.96 * se_rate],
            "inside_range_median_mm": range_rel["inside_median"],
            "inside_azimuth_median_mm": azimuth_rel["inside_median"],
            "background_range_median_mm": range_rel["background_median"],
            "background_azimuth_median_mm": azimuth_rel["background_median"],
        })
        pairs.append(record)
    measured = [
        p for p in pairs
        if p.get("status") in {"MEASURED", "BELOW_FLOOR"}
        and math.isfinite(p.get("interval_rate_standard_error_mm_day", float("nan")))
        and p["interval_rate_standard_error_mm_day"] > 0
    ]
    pooled: dict[str, Any] | None = None
    if measured:
        weights = [
            1.0 / (p["interval_rate_standard_error_mm_day"] ** 2) for p in measured
        ]
        total_weight = sum(weights)
        pooled_rate = sum(
            w * p["interval_rate_mm_day"] for w, p in zip(weights, measured)
        ) / total_weight
        pooled_se = math.sqrt(1.0 / total_weight)
        pooled = {
            "estimator": "inverse-variance-weighted mean of per-pair interval rates",
            "window": "window-average rate over the pairs used; not an instantaneous rate",
            "pair_count": len(measured),
            "rate_mm_day": pooled_rate,
            "standard_error_mm_day": pooled_se,
            "ci_95pct_mm_day": [pooled_rate - 1.96 * pooled_se, pooled_rate + 1.96 * pooled_se],
        }
    return {
        "family": "GOFF",
        "estimator": "per-pair relative median offset (inside minus AOI background) / span",
        "status": "MEASURED" if measured else "WITHHELD_NO_MEASURED_PAIRS",
        "pairs": pairs,
        "pooled_interval_rate": pooled,
    }


def _measure_gunw_series(
    items: list[dict[str, Any]],
    mask: np.ndarray,
    inside_aoi: np.ndarray,
) -> dict[str, Any]:
    """GUNW LOS OLS velocity inside the polygon, per repeated network."""
    _ensure_science_path()
    from timeseries import Pair, connected_components, invert_component, jackknife

    pairs: list[dict[str, Any]] = []
    pair_objects: list[Pair] = []
    for item in items:
        row = item["row"]
        identity = item["identity"]
        record: dict[str, Any] = {
            "product_id": row.get("id"),
            "granule_name": row.get("granule_name"),
            "reference_date": identity["reference_date"],
            "secondary_date": identity["secondary_date"],
            "source_sha256": item["raster"]["source_sha256"],
        }
        inside = mask & item["raster"]["valid"]
        background = inside_aoi & (~mask) & item["raster"]["valid"]
        relative = _relative_median(item["raster"]["los_mm"], inside, background)
        if relative.get("status") != "MEASURED":
            record["status"] = relative.get("status")
            record["detail"] = relative
            pairs.append(record)
            continue
        try:
            ref_day = date.fromisoformat(identity["reference_date"][:10])
            sec_day = date.fromisoformat(identity["secondary_date"][:10])
        except (TypeError, ValueError):
            record["status"] = "INVALID_PAIR_DATES"
            pairs.append(record)
            continue
        record.update({
            "status": "MEASURED",
            "relative_los_median_mm": relative["relative_median"],
            "relative_los_standard_error_mm": relative["relative_standard_error"],
            "inside_pixels": int(relative["inside_pixels"]),
            "background_pixels": int(relative["background_pixels"]),
            "inside_los_median_mm": relative["inside_median"],
            "background_los_median_mm": relative["background_median"],
        })
        pairs.append(record)
        pair_objects.append(Pair(
            path=int(identity["track"]),
            direction=identity["direction"],
            ref=ref_day, sec=sec_day,
            value=float(relative["relative_median"]),
            n_px=int(relative["inside_pixels"]),
            coherence=None,
            source=str(row.get("granule_name") or ""),
        ))
    networks: list[dict[str, Any]] = []
    by_network: dict[tuple, list[Pair]] = {}
    for pair in pair_objects:
        by_network.setdefault(pair.network_key(), []).append(pair)
    for key, members in sorted(by_network.items(), key=lambda kv: str(kv[0])):
        label = members[0].network_label()
        network: dict[str, Any] = {
            "network_key": [str(part) for part in key],
            "network_label": label,
            "pair_count": len(members),
        }
        components = connected_components(members)
        network["components"] = []
        for index, epochs in enumerate(components):
            if len(epochs) < 3:
                network["components"].append({
                    "component": index,
                    "epochs": [e.isoformat() for e in epochs],
                    "status": "WITHHELD_TOO_FEW_EPOCHS",
                    "reason": "A linear velocity needs at least three epochs.",
                })
                continue
            result = invert_component(members, epochs)
            if "error" in result:
                network["components"].append({
                    "component": index,
                    "epochs": [e.isoformat() for e in epochs],
                    "status": "WITHHELD_INVERSION_REFUSED",
                    "reason": str(result["error"]),
                    "design_matrix_rank": result.get("design_matrix_rank"),
                })
                continue
            velocity = result.get("velocity_mm_per_day")
            velocity_err = result.get("velocity_err_mm_per_day")
            if velocity is None or not math.isfinite(velocity):
                network["components"].append({
                    "component": index,
                    "epochs": [e.isoformat() for e in epochs],
                    "status": "WITHHELD_NO_VELOCITY",
                })
                continue
            if velocity_err is None or not math.isfinite(velocity_err):
                network["components"].append({
                    "component": index,
                    "epochs": [e.isoformat() for e in epochs],
                    "status": "WITHHELD_NO_UNCERTAINTY",
                    "reason": (
                        "The network is exactly determined (no residual "
                        "degrees of freedom), so no data-derived uncertainty "
                        "exists for the velocity. A bare velocity is never "
                        "reported."
                    ),
                    "withheld_point_estimate_mm_day": float(velocity),
                    "network_status": result.get("network_status"),
                })
                continue
            entry: dict[str, Any] = {
                "component": index,
                "epochs": [e.isoformat() for e in epochs],
                "status": "MEASURED",
                "velocity_mm_day": float(velocity),
                "velocity_standard_error_mm_day": float(velocity_err),
                "velocity_95pct_ci_mm_day": [
                    float(velocity) - 1.96 * float(velocity_err),
                    float(velocity) + 1.96 * float(velocity_err),
                ],
                "velocity_mm_year": float(velocity) * 365.25,
                "velocity_year_standard_error_mm_year": float(velocity_err) * 365.25,
                "cumulative_mm": [float(v) for v in result["cumulative_mm"]],
                "cumulative_error_mm": [
                    (float(v) if math.isfinite(v) else None)
                    for v in result["error_mm"]
                ],
                "residual_rms_mm": result.get("residual_rms_mm"),
                "degrees_of_freedom": result.get("dof"),
                "network_status": result.get("network_status"),
                "n_pairs": result.get("n_pairs"),
            }
            jack = jackknife(label, index, members, epochs)
            entry["jackknife"] = (
                {
                    "testable": bool(jack.get("testable")),
                    "robust": jack.get("robust"),
                    "jackknife_min_mm_day": jack.get("jackknife_min"),
                    "jackknife_max_mm_day": jack.get("jackknife_max"),
                } if jack is not None else {"testable": False}
            )
            network["components"].append(entry)
        measured = [
            c for c in network["components"] if c.get("status") == "MEASURED"
        ]
        network["status"] = "MEASURED" if measured else "WITHHELD"
        networks.append(network)
    return {
        "family": "GUNW",
        "estimator": "line-of-sight OLS velocity from inside-polygon relative "
                     "medians, per repeated network (timeseries.invert_component)",
        "status": (
            "MEASURED" if any(n["status"] == "MEASURED" for n in networks)
            else "WITHHELD_NO_COMPATIBLE_REPEATED_NETWORK"
            if not networks else "WITHHELD"
        ),
        "pairs": pairs,
        "networks": networks,
    }


def run_stage2(
    flagged_features: list[dict[str, Any]],
    products: list[dict[str, Any]],
    root: Path,
    out_dir: Path,
    aoi_wkt: str,
    *,
    policy_version: str = "2.0",
    originating_job_id: str | None = None,
    science_revision: str = "",
) -> dict[str, Any]:
    """Measure velocity only inside each flagged polygon.

    flagged_features are GeoJSON features from the Stage 1 screen
    (candidates.geojson). products are the Stage 1 result rows with
    exports. root is the artifact root the export paths are relative to.
    Writes stage2-result.json plus one mask raster per polygon.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, Any] = {
        "schema_version": STAGE2_SCHEMA,
        "status": "COMPLETED",
        "contract_version": STAGE2_CONTRACT_VERSION,
        "flagging_policy_version": policy_version,
        "science_revision": science_revision,
        "originating_job_id": originating_job_id,
        "aoi_wkt": aoi_wkt,
        "inverse_velocity": dict(INVERSE_VELOCITY_DECISION),
        "limits": list(STAGE2_LIMITS),
        "polygons": [],
        "rejected_products": [],
        "warnings": [],
    }
    if not flagged_features:
        result["status"] = "NO_FLAGGED_POLYGONS"
        result["warnings"].append(
            "No flagged polygon was supplied, so no flagged-only velocity "
            "was measured. This is not a measurement of zero motion."
        )
        (out_dir / "stage2-result.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        return result

    match = re.fullmatch(
        r"\s*POLYGON\s*\(\(\s*(.*?)\s*\)\)\s*", aoi_wkt, flags=re.IGNORECASE
    )
    if not match:
        result["status"] = "FAILED"
        result["error"] = "AOI_WKT_MUST_BE_A_SINGLE_RING_POLYGON"
        (out_dir / "stage2-result.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        return result
    aoi_ring: list[list[float]] = []
    for item in match.group(1).split(","):
        parts = item.split()
        lon, lat = float(parts[0]), float(parts[1])
        aoi_ring.append([lon, lat])
    aoi_geometry = {"type": "Polygon", "coordinates": [aoi_ring]}

    # Read every usable export once; group by family and series.
    by_family_series: dict[str, dict[tuple[str, ...], list[dict[str, Any]]]] = {
        "GOFF": {}, "GUNW": {},
    }
    for row in products:
        family = str(row.get("product_type") or "").upper()
        if family not in by_family_series:
            continue
        identity = _granule_identity(str(row.get("granule_name") or ""))
        if identity is None:
            result["rejected_products"].append({
                "product_id": row.get("id"), "reason": "GRANULE_ID_UNPARSEABLE",
            })
            continue
        exports = row.get("exports") or []
        candidates = [
            str(e.get("relative_path") or "")
            for e in exports
            if str(e.get("relative_path") or "").lower().endswith((".tif", ".tiff"))
            and family in Path(str(e.get("relative_path") or "")).name.upper()
        ]
        if len(candidates) != 1:
            result["rejected_products"].append({
                "product_id": row.get("id"), "reason": "EXPECTED_ONE_EXPORT",
            })
            continue
        path = (root / candidates[0]).resolve()
        try:
            path.relative_to(root.resolve())
        except ValueError:
            result["rejected_products"].append({
                "product_id": row.get("id"), "reason": "EXPORT_PATH_ESCAPES_ROOT",
            })
            continue
        if not path.is_file():
            result["rejected_products"].append({
                "product_id": row.get("id"), "reason": "EXPORT_FILE_MISSING",
            })
            continue
        try:
            raster = _read_raster(path, row, family)
        except (OSError, ValueError, rasterio.errors.RasterioError) as exc:
            result["rejected_products"].append({
                "product_id": row.get("id"),
                "reason": type(exc).__name__ + ":" + str(exc)[:200],
            })
            continue
        key = raster["series_key"]
        by_family_series[family].setdefault(key, []).append({
            "row": row, "identity": identity, "raster": raster,
        })

    product_stats: dict[str, dict[str, Any]] = {}
    for row in products:
        stats = row.get("stats") if isinstance(row.get("stats"), dict) else {}
        product_stats[str(row.get("id") or "")] = {
            "detect_floor_mm_day": stats.get("detect_floor_mm_day"),
        }

    for feature in flagged_features:
        properties = feature.get("properties") or {}
        candidate_id = str(properties.get("candidate_id") or "UNKNOWN")
        polygon_dir = out_dir / candidate_id
        polygon_dir.mkdir(parents=True, exist_ok=True)
        try:
            validated = validate_flagged_polygon(feature.get("geometry") or {})
        except ValueError as exc:
            result["polygons"].append({
                "candidate_id": candidate_id,
                "status": "INVALID_FLAGGED_POLYGON",
                "error": str(exc),
            })
            continue
        polygon_result: dict[str, Any] = {
            "candidate_id": candidate_id,
            "series_id": properties.get("series_id"),
            "status": "MEASURED",
            "flagged_polygon": feature.get("geometry"),
            # The geometry as received, so the measurement stays auditable:
            # a multipolygon is measured over its union, holes excluded.
            "flagged_geometry": {
                "type": validated["type"],
                "part_count": validated["part_count"],
                "ring_count": validated["ring_count"],
                "interior_ring_count": validated["interior_ring_count"],
                "area_km2": validated["area_km2"],
            },
            "flagging_policy_version": policy_version,
        }
        # One grid per family-series; the mask is written per grid used.
        masks_written: list[dict[str, Any]] = []
        goff_results: list[dict[str, Any]] = []
        gunw_results: list[dict[str, Any]] = []
        for family, series_map in by_family_series.items():
            for series_key, items in sorted(series_map.items()):
                first = items[0]["raster"]
                grid_ok = all(
                    _same_grid(first, item["raster"]) for item in items
                )
                if not grid_ok:
                    (goff_results if family == "GOFF" else gunw_results).append({
                        "family": family,
                        "series_key": [str(p) for p in series_key],
                        "status": "INCOMPATIBLE_GRID_SERIES_WITHHELD",
                    })
                    continue
                mask = _polygon_mask(
                    validated, first["crs"], first["transform"], first["shape"]
                )
                inside_aoi = _polygon_mask(
                    aoi_geometry, first["crs"], first["transform"], first["shape"]
                )
                mask_path = (
                    polygon_dir
                    / f"mask_{family}_{'_'.join(str(p) for p in series_key)}.tif"
                )
                mask_out = np.where(mask, np.uint8(1), np.uint8(0))
                mask_out[~inside_aoi] = np.uint8(255)
                with rasterio.open(
                    mask_path, "w", driver="GTiff",
                    width=mask.shape[1], height=mask.shape[0], count=1,
                    dtype="uint8", crs=first["crs"], transform=first["transform"],
                    nodata=255, compress="deflate",
                ) as dst:
                    dst.write(mask_out, 1)
                    dst.set_band_description(1, "Stage 2 flagged-polygon mask; 1=inside, 0=outside, 255=outside AOI")
                    dst.update_tags(
                        schema=STAGE2_SCHEMA, candidate_id=candidate_id,
                        flagging_policy_version=policy_version,
                    )
                masks_written.append({
                    "family": family,
                    "series_key": [str(p) for p in series_key],
                    "path": str(mask_path.relative_to(out_dir.resolve())).replace("\\", "/"),
                    "sha256": sha256_file(mask_path),
                    "mask_pixels": int(mask.sum()),
                    "crs": str(first["crs"]),
                    "shape": list(first["shape"]),
                })
                if family == "GOFF":
                    measured = _measure_goff_series(items, mask, inside_aoi, product_stats)
                    measured["series_key"] = [str(p) for p in series_key]
                    goff_results.append(measured)
                else:
                    measured = _measure_gunw_series(items, mask, inside_aoi)
                    measured["series_key"] = [str(p) for p in series_key]
                    gunw_results.append(measured)
        polygon_result["mask_rasters"] = masks_written
        polygon_result["goff"] = goff_results
        polygon_result["gunw"] = gunw_results
        if not masks_written:
            polygon_result["status"] = "WITHHELD_NO_USABLE_EXPORTS"
        elif all(
            g.get("status", "").startswith("WITHHELD")
            for g in goff_results + gunw_results
        ):
            polygon_result["status"] = "WITHHELD_ALL_ESTIMATORS"
        polygon_result["limits"] = list(STAGE2_LIMITS)
        result["polygons"].append(polygon_result)

    if any(p.get("status") == "WITHHELD_ALL_ESTIMATORS" for p in result["polygons"]):
        result["status"] = "COMPLETED_WITH_WITHHELD_ESTIMATORS"
    if any(p.get("status") == "INVALID_FLAGGED_POLYGON" for p in result["polygons"]):
        result["status"] = "COMPLETED_WITH_INVALID_POLYGONS"
    (out_dir / "stage2-result.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return result
