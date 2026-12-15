from __future__ import annotations

import inspect
import json
import math
from pathlib import Path

import numpy as np
import pytest
import rasterio
from pyproj import Transformer
from rasterio.transform import Affine

from tools.aoi_wide_displacement_screen import (
    FLAGGING_POLICY,
    FLAGGING_POLICY_STATUS,
    FLAGGING_POLICY_VERSION,
    _box_sum,
    _pair_offset_threshold_m,
    policy_parameters,
    run_aoi_wide_screen,
)


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def test_flagging_policy_matches_code() -> None:
    """Frozen policy v2.0 JSON must equal the code that implements it.

    The JSON artifact is the citable record; FLAGGING_POLICY is what runs.
    Any drift between them is a policy defect, so this test fails on drift.
    """
    artifact = json.loads(
        (_repo_root() / "docs" / "policies" / "flagging-policy-v2.0.json")
        .read_text(encoding="utf-8")
    )
    assert artifact["version"] == FLAGGING_POLICY_VERSION == "2.0"
    assert artifact["status"] == "FROZEN"
    assert artifact["calibration_status"] == FLAGGING_POLICY_STATUS
    assert artifact["science_revision_short"] == "006d4cd"
    screen_params = artifact["screens"]["aoi_wide_displacement_screen"]["parameters"]
    assert set(screen_params) == set(FLAGGING_POLICY)
    for name, spec in screen_params.items():
        assert FLAGGING_POLICY[name] == spec["value"], name
    assert policy_parameters() == FLAGGING_POLICY
    # The function defaults themselves must be the policy values, so a
    # caller that passes nothing runs exactly the frozen rule.
    signature = inspect.signature(run_aoi_wide_screen)
    for name, value in FLAGGING_POLICY.items():
        assert signature.parameters[name].default == value, name
    # The corroborating candidate screen's recorded values must also match
    # its implementation.
    from dashboard.aoi_displacement_candidates import (
        build_aoi_spatial_candidate_report,
    )

    candidate_params = artifact["screens"]["aoi_spatial_candidate_report"]["parameters"]
    candidate_signature = inspect.signature(build_aoi_spatial_candidate_report)
    assert candidate_signature.parameters["threshold_robust_z"].default == candidate_params["threshold_robust_z"]["value"]
    assert candidate_signature.parameters["minimum_repeat_pairs"].default == candidate_params["minimum_repeat_pairs"]["value"]
    assert candidate_signature.parameters["minimum_component_pixels"].default == candidate_params["minimum_component_pixels"]["value"]
    assert candidate_signature.parameters["minimum_valid_pixels"].default == candidate_params["minimum_valid_pixels"]["value"]
    assert candidate_signature.parameters["background_window_pixels"].default == candidate_params["background_window_pixels"]["value"]


def test_flagging_policy_v1_frozen_unchanged() -> None:
    """Policy v1.0 is frozen: its file must still record 10 px and FROZEN.

    A frozen version is never edited in place. If this fails, v1.0 was
    rewritten instead of superseded by v2.0.
    """
    artifact = json.loads(
        (_repo_root() / "docs" / "policies" / "flagging-policy-v1.0.json")
        .read_text(encoding="utf-8")
    )
    assert artifact["version"] == "1.0"
    assert artifact["status"] == "FROZEN"
    assert artifact["calibration_status"] == "UNCALIBRATED_EXPLORATORY"
    screen_params = artifact["screens"]["aoi_wide_displacement_screen"]["parameters"]
    assert screen_params["minimum_component_pixels"]["value"] == 10


def test_screen_summary_records_flagging_policy(tmp_path: Path) -> None:
    """A test run's output must reference the policy by name and version."""
    rows = [
        _write_goff(tmp_path, "GOFF-001", "20260620", "20260702", seed=1),
        _write_goff(tmp_path, "GOFF-003", "20260702", "20260714", seed=2),
    ]
    result = run_aoi_wide_screen(
        rows, tmp_path, tmp_path / "aoi-wide-displacement-screen", _aoi_wkt(),
    )
    policy = result["flagging_policy"]
    assert policy["name"] == "SARGuardian Flagging Policy"
    assert policy["version"] == "2.0"
    assert policy["status"] == "UNCALIBRATED_EXPLORATORY"
    assert result["method"]["policy_version"] == "2.0"


def _write_goff(
    root: Path,
    product_id: str,
    reference: str,
    secondary: str,
    *,
    seed: int = 1,
    add_patch: bool = True,
    add_outside_patch: bool = False,
    low_quality_patch: bool = False,
    patch_sign: float = 1.0,
    crid: str = "P05023",
    bandwidth: str = "4000",
    transform: Affine | None = None,
) -> dict:
    width, height = 120, 100
    transform = transform or Affine(80.0, 0.0, 500000.0, 0.0, -80.0, 3100000.0)
    rng = np.random.default_rng(seed)
    range_mm = rng.normal(0.0, 4.0, (height, width)).astype(np.float32)
    azimuth_mm = rng.normal(0.0, 4.0, (height, width)).astype(np.float32)
    corr = np.full((height, width), 0.9, dtype=np.float32)
    if add_patch:
        range_mm[45:66, 50:71] += 1000.0 * patch_sign
        azimuth_mm[45:66, 50:71] += 250.0 * patch_sign
    if add_outside_patch:
        # Opposite-sign patch outside any flag covering the inside patch.
        range_mm[10:20, 10:20] -= 1000.0 * patch_sign
        azimuth_mm[10:20, 10:20] -= 250.0 * patch_sign
    if low_quality_patch:
        corr[45:66, 50:71] = 0.1
    name = (
        f"NISAR_L2_PR_GOFF_023_098_A_016_024_{bandwidth}_SH_"
        f"{reference}T233921_{reference}T233956_"
        f"{secondary}T233920_{secondary}T233955_{crid}_N_F_J_001.h5"
    )
    out_dir = root / "product-data" / product_id
    out_dir.mkdir(parents=True, exist_ok=True)
    raster_rel = f"product-data/{product_id}/GOFF_{reference}_{secondary}_PR_HH-layer2.tif"
    raster_path = root / raster_rel
    with rasterio.open(
        raster_path, "w", driver="GTiff", width=width, height=height, count=3,
        dtype="float32", crs="EPSG:32645", transform=transform, nodata=np.nan,
    ) as ds:
        ds.write(range_mm, 1)
        ds.write(azimuth_mm, 2)
        ds.write(corr, 3)
        ds.set_band_description(1, "slant-range offset (mm)")
        ds.set_band_description(2, "along-track offset (mm)")
        ds.set_band_description(3, "correlation")
        ds.update_tags(
            aoi_mask_applied="true", grid_policy="common_aoi_lattice",
            correlation_min="0.3", crid=crid, source=name,
            reference=reference, secondary=secondary, export_status="WRITTEN",
        )
    valid = int(np.isfinite(range_mm).sum())
    return {
        "id": product_id, "product_type": "GOFF", "granule_name": name,
        "reference_date": f"{reference[:4]}-{reference[4:6]}-{reference[6:8]}",
        "secondary_date": f"{secondary[:4]}-{secondary[4:6]}-{secondary[6:8]}",
        "valid_pixels": valid, "crid": crid,
        "exports": [{"relative_path": raster_rel}],
    }


def _write_gunw(
    root: Path,
    product_id: str,
    reference: str,
    secondary: str,
    *,
    seed: int = 1,
    inside_offset_mm: float = 0.0,
    outside_offset_mm: float = 0.0,
    frame: str = "016",
    transform: Affine | None = None,
) -> dict:
    """Write a synthetic 2-band GUNW export (LOS mm, coherence).

    inside_offset_mm is added over the patch rows 45:66, cols 50:71;
    outside_offset_mm over rows 10:20, cols 10:20.
    """
    width, height = 120, 100
    transform = transform or Affine(80.0, 0.0, 500000.0, 0.0, -80.0, 3100000.0)
    rng = np.random.default_rng(seed)
    los_mm = rng.normal(0.0, 4.0, (height, width)).astype(np.float32)
    coherence = np.full((height, width), 0.9, dtype=np.float32)
    los_mm[45:66, 50:71] += inside_offset_mm
    los_mm[10:20, 10:20] += outside_offset_mm
    name = (
        f"NISAR_L2_PR_GUNW_023_098_A_{frame}_024_4000_SH_"
        f"{reference}T233921_{reference}T233956_"
        f"{secondary}T233920_{secondary}T233955_P05023_N_F_J_001.h5"
    )
    out_dir = root / "product-data" / product_id
    out_dir.mkdir(parents=True, exist_ok=True)
    raster_rel = f"product-data/{product_id}/GUNW_{reference}_{secondary}_PR.tif"
    raster_path = root / raster_rel
    with rasterio.open(
        raster_path, "w", driver="GTiff", width=width, height=height, count=2,
        dtype="float32", crs="EPSG:32645", transform=transform, nodata=np.nan,
    ) as ds:
        ds.write(los_mm, 1)
        ds.write(coherence, 2)
        ds.set_band_description(1, "LOS displacement (mm)")
        ds.set_band_description(2, "coherence")
        ds.update_tags(
            aoi_mask_applied="true", grid_policy="common_aoi_lattice",
            correlation_min="0.3", crid="P05023", source=name,
            reference=reference, secondary=secondary, export_status="WRITTEN",
        )
    return {
        "id": product_id, "product_type": "GUNW", "granule_name": name,
        "reference_date": f"{reference[:4]}-{reference[4:6]}-{reference[6:8]}",
        "secondary_date": f"{secondary[:4]}-{secondary[4:6]}-{secondary[6:8]}",
        "valid_pixels": int(np.isfinite(los_mm).sum()), "crid": "P05023",
        "exports": [{"relative_path": raster_rel}],
    }


def _patch_polygon_wkt(margin_px: int = 1) -> str:
    """WKT for a polygon covering the synthetic patch (rows 45:66, cols 50:71)."""
    transform = Affine(80.0, 0.0, 500000.0, 0.0, -80.0, 3100000.0)
    x0 = transform.c + (50 - margin_px) * 80
    x1 = transform.c + (71 + margin_px) * 80
    y0 = transform.f - (66 + margin_px) * 80
    y1 = transform.f - (45 - margin_px) * 80
    project = Transformer.from_crs("EPSG:32645", "EPSG:4326", always_xy=True)
    corners = [(x0, y1), (x1, y1), (x1, y0), (x0, y0), (x0, y1)]
    coords_wgs = [project.transform(x, y) for x, y in corners]
    return "POLYGON ((" + ", ".join(f"{lon:.9f} {lat:.9f}" for lon, lat in coords_wgs) + "))"


def _pixel_rect_ring(row0: int, row1: int, col0: int, col1: int) -> list[list[float]]:
    """WGS84 ring for a pixel rectangle on the synthetic grid.

    The rectangle covers rows row0:row1 and cols col0:col1 (half-open,
    as in the raster writes). A pixel centre is inside exactly when its
    row is in row0:row1-1 and its column in col0:col1-1, so a hole ring
    built this way excludes exactly (row1 - row0) * (col1 - col0)
    pixels.
    """
    transform = Affine(80.0, 0.0, 500000.0, 0.0, -80.0, 3100000.0)
    x0 = transform.c + col0 * 80
    x1 = transform.c + col1 * 80
    y0 = transform.f - row1 * 80
    y1 = transform.f - row0 * 80
    project = Transformer.from_crs("EPSG:32645", "EPSG:4326", always_xy=True)
    corners = [(x0, y1), (x1, y1), (x1, y0), (x0, y0), (x0, y1)]
    return [[lon, lat] for lon, lat in (project.transform(x, y) for x, y in corners)]


def _flagged_feature(candidate_id: str = "GOFF_PR_P05023_A098_F016_BW4000_SH-C001") -> dict:
    ring_text = _patch_polygon_wkt().removeprefix("POLYGON ((").removesuffix("))")
    ring = [
        [float(part) for part in item.split()]
        for item in ring_text.split(",")
    ]
    return {
        "type": "Feature",
        "properties": {
            "candidate_id": candidate_id,
            "series_id": "GOFF_PR_P05023_A098_F016_BW4000_SH",
        },
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }


def _aoi_wkt() -> str:
    transform = Affine(80.0, 0.0, 500000.0, 0.0, -80.0, 3100000.0)
    coordinates = [
        (transform.c + 10 * 80, transform.f - 5 * 80),
        (transform.c + 110 * 80, transform.f - 5 * 80),
        (transform.c + 110 * 80, transform.f - 95 * 80),
        (transform.c + 10 * 80, transform.f - 95 * 80),
        (transform.c + 10 * 80, transform.f - 5 * 80),
    ]
    project = Transformer.from_crs("EPSG:32645", "EPSG:4326", always_xy=True)
    coords_wgs = [project.transform(x, y) for x, y in coordinates]
    return "POLYGON ((" + ", ".join(f"{lon:.9f} {lat:.9f}" for lon, lat in coords_wgs) + "))"


def test_box_sum_preserves_shape_and_edge_windows() -> None:
    values = np.arange(35, dtype=np.float32).reshape(5, 7)
    result = _box_sum(values, 3)
    padded = np.pad(values.astype(float), 1)
    expected = np.zeros_like(values, dtype=float)
    for row in range(values.shape[0]):
        for col in range(values.shape[1]):
            expected[row, col] = padded[row:row + 3, col:col + 3].sum()
    assert result.shape == values.shape
    np.testing.assert_allclose(result, expected, rtol=0, atol=1e-5)


def test_target_free_aoi_screen_finds_a_persistent_coherent_patch(tmp_path: Path) -> None:
    rows = [
        _write_goff(tmp_path, "GOFF-001", "20260620", "20260702", seed=1),
        _write_goff(tmp_path, "GOFF-003", "20260702", "20260714", seed=2),
    ]
    result = run_aoi_wide_screen(
        rows, tmp_path, tmp_path / "aoi-wide-displacement-screen", _aoi_wkt(),
        local_window_px=41, direction_window_px=5, minimum_offset_anomaly_m=0.25,
        minimum_robust_z=4.0, minimum_directional_coherence=0.75,
        minimum_pairs=2, minimum_component_pixels=10,
    )
    assert result["purpose"] == "FIND_DISPLACEMENTS_AOI_WIDE"
    assert result["target_required"] is False
    assert result["target_coordinates_used"] is False
    assert result["status"] == "COMPLETED_EXPLORATORY_RANKING"
    assert result["candidate_count"] >= 1
    assert result["series"][0]["candidate_components"] >= 1
    geojson_path = tmp_path / result["candidates_geojson"]
    geojson = json.loads(geojson_path.read_text(encoding="utf-8"))
    assert len(geojson["features"]) >= 1
    assert all(feature["properties"]["crid"] == "P05023" for feature in geojson["features"])
    with rasterio.open(tmp_path / result["series"][0]["candidate_mask_raster"]) as ds:
        assert ds.read(1)[55, 60] == 1
        assert ds.crs.to_epsg() == 32645


def test_low_correlation_patch_is_rejected_and_not_called_zero_motion(tmp_path: Path) -> None:
    rows = [
        _write_goff(tmp_path, "GOFF-001", "20260620", "20260702", seed=1, low_quality_patch=True),
        _write_goff(tmp_path, "GOFF-003", "20260702", "20260714", seed=2, low_quality_patch=True),
    ]
    result = run_aoi_wide_screen(
        rows, tmp_path, tmp_path / "aoi-wide-displacement-screen", _aoi_wkt(),
    )
    assert result["candidate_count"] == 0
    assert result["target_required"] is False
    assert any("zero candidate count does not prove zero displacement" in warning.lower()
               for warning in result["warnings"])


def test_single_pair_does_not_claim_temporal_persistence(tmp_path: Path) -> None:
    row = _write_goff(tmp_path, "GOFF-001", "20260620", "20260702")
    result = run_aoi_wide_screen(
        [row], tmp_path, tmp_path / "aoi-wide-displacement-screen", _aoi_wkt(),
    )
    assert result["status"] == "INSUFFICIENT_TEMPORAL_SUPPORT"
    assert result["candidate_count"] == 0
    assert result["series"][0]["status"] == "INSUFFICIENT_TEMPORAL_SUPPORT"


def test_duplicate_dates_do_not_count_as_two_temporal_pairs(tmp_path: Path) -> None:
    rows = [
        _write_goff(tmp_path, "GOFF-001", "20260620", "20260702", seed=1),
        _write_goff(tmp_path, "GOFF-002", "20260620", "20260702", seed=2),
    ]
    result = run_aoi_wide_screen(
        rows, tmp_path, tmp_path / "aoi-wide-displacement-screen", _aoi_wkt(),
    )
    assert result["status"] == "INSUFFICIENT_TEMPORAL_SUPPORT"
    assert len(result["duplicate_intervals_excluded"]) == 1
    assert result["series"][0]["pair_count"] == 1


def test_different_crids_are_kept_in_separate_series(tmp_path: Path) -> None:
    rows = [
        _write_goff(tmp_path, "GOFF-001", "20260620", "20260702", crid="P05023"),
        _write_goff(tmp_path, "GOFF-003", "20260702", "20260714", crid="X05026"),
    ]
    result = run_aoi_wide_screen(
        rows, tmp_path, tmp_path / "aoi-wide-displacement-screen", _aoi_wkt(),
    )
    assert len(result["series"]) == 2
    assert {series["crid"] for series in result["series"]} == {"P05023", "X05026"}
    assert result["candidate_count"] == 0



def test_opposing_pairwise_directions_do_not_pass_persistence_gate(tmp_path: Path) -> None:
    rows = [
        _write_goff(tmp_path, "GOFF-001", "20260620", "20260702", seed=1, patch_sign=1.0),
        _write_goff(tmp_path, "GOFF-003", "20260702", "20260714", seed=2, patch_sign=-1.0),
    ]
    result = run_aoi_wide_screen(
        rows, tmp_path, tmp_path / "aoi-wide-displacement-screen", _aoi_wkt(),
        local_window_px=41, direction_window_px=5, minimum_offset_anomaly_m=0.25,
        minimum_robust_z=4.0, minimum_directional_coherence=0.75,
        minimum_cross_pair_directional_coherence=0.75,
        minimum_pairs=2, minimum_component_pixels=10,
    )
    assert result["status"] == "COMPLETED_EXPLORATORY_RANKING"
    assert result["candidate_count"] == 0
    series = result["series"][0]
    assert series["persistent_pixels_before_direction_gate"] > 0
    assert series["persistent_pixels_after_direction_gate"] == 0



def test_different_bandwidths_have_distinct_output_series_ids(tmp_path: Path) -> None:
    rows = [
        _write_goff(tmp_path, "GOFF-001", "20260620", "20260702", bandwidth="4000"),
        _write_goff(tmp_path, "GOFF-003", "20260702", "20260714", bandwidth="2000"),
    ]
    result = run_aoi_wide_screen(
        rows, tmp_path, tmp_path / "aoi-wide-displacement-screen", _aoi_wkt(),
    )
    assert len(result["series"]) == 2
    assert len({series["series_id"] for series in result["series"]}) == 2


def test_noise_only_control_flags_nothing(tmp_path: Path) -> None:
    """Synthetic stable ground through the real screen must flag nothing.

    This is a control test of the screening machinery, not a real control
    run: pure-noise GOFF rasters carry no coherent patch. It exercises the
    same code path the real stable-ground control will use, and it must
    return zero candidates rather than a spurious flag.
    """
    rows = [
        _write_goff(tmp_path, "GOFF-001", "20260620", "20260702", seed=11, add_patch=False),
        _write_goff(tmp_path, "GOFF-003", "20260702", "20260714", seed=12, add_patch=False),
    ]
    result = run_aoi_wide_screen(
        rows, tmp_path, tmp_path / "aoi-wide-displacement-screen", _aoi_wkt(),
    )
    assert result["status"] == "COMPLETED_EXPLORATORY_RANKING"
    assert result["candidate_count"] == 0
    from calibration.calibrate_flagging import control_metrics

    metrics = control_metrics(result, label="synthetic-control")
    assert metrics["candidate_components"] == 0
    assert metrics["persistent_pixels"] == 0
    assert metrics["flagged_fraction_of_valid_pixels"] == 0.0
    assert metrics["denominator"].startswith("valid AOI pixels")


def test_control_metrics_counts_flagged_and_reports_denominator(tmp_path: Path) -> None:
    from calibration.calibrate_flagging import control_metrics

    rows = [
        _write_goff(tmp_path, "GOFF-001", "20260620", "20260702", seed=1),
        _write_goff(tmp_path, "GOFF-003", "20260702", "20260714", seed=2),
    ]
    result = run_aoi_wide_screen(
        rows, tmp_path, tmp_path / "aoi-wide-displacement-screen", _aoi_wkt(),
    )
    metrics = control_metrics(result, label="synthetic-positive")
    assert metrics["candidate_components"] >= 1
    assert metrics["persistent_pixels"] > 0
    assert metrics["flagged_area_km2"] is None  # no pixel area supplied: not guessed
    assert "km2 not computed" in metrics["denominator"]


def test_summarize_reader_floors_uses_only_supplied_values() -> None:
    from calibration.calibrate_flagging import summarize_reader_floors

    summary = summarize_reader_floors([
        {"detect_floor_mm_day": 20.0, "range_mad_sigma_mm": 80.0,
         "azimuth_mad_sigma_mm": 340.0, "span_days": 12, "valid_px": 100},
        {"detect_floor_mm_day": 40.0, "range_mad_sigma_mm": 160.0,
         "azimuth_mad_sigma_mm": 400.0, "span_days": 12, "valid_px": 200},
        {"span_days": 24, "valid_px": 50},  # missing floor/sigmas: counted, not filled
    ])
    floors = summary["detect_floor_mm_day"]
    assert floors["n"] == 2 and floors["missing"] == 1
    assert floors["min"] == 20.0 and floors["max"] == 40.0
    assert floors["median"] == 30.0
    assert summary["valid_pixels_total"] == 350
    assert summary["span_days"] == [12.0, 24.0]


def test_threshold_sensitivity_needs_two_sets(tmp_path: Path) -> None:
    from calibration.calibrate_flagging import threshold_sensitivity

    rows = [
        _write_goff(tmp_path, "GOFF-001", "20260620", "20260702", seed=1),
        _write_goff(tmp_path, "GOFF-003", "20260702", "20260714", seed=2),
    ]
    result = run_aoi_wide_screen(
        rows, tmp_path, tmp_path / "aoi-wide-displacement-screen", _aoi_wkt(),
    )
    one = threshold_sensitivity([{"label": "v1.0", "screen_summary": result}])
    assert one["status"] == "NOT_RUN"
    two = threshold_sensitivity([
        {"label": "v1.0", "screen_summary": result},
        {"label": "v1.0-repeat", "screen_summary": result},
    ])
    assert two["status"] == "MEASURED"
    assert len(two["sets"]) == 2


def test_calibration_report_marks_uncalibrated_without_control() -> None:
    from calibration.calibrate_flagging import calibration_report, evaluate_threshold_set

    report = calibration_report(
        policy_version="2.0", science_revision="006d4cd",
        control=None, positive=None, positive_floors=None,
        sensitivity=None, target_components=None,
        control_job=None, positive_job=None,
    )
    assert report["calibration_status"] == "NOT_CALIBRATED"
    assert report["formal_calibration_status"] == "NOT_CALIBRATED"
    assert report["criteria_status"] == "C1_C7_NOT_ALL_PASS"
    assert report["criteria"]["C1"]["status"] == "NOT_RUN"
    assert report["criteria"]["C3"]["status"] == "OPEN_TARGET_NOT_APPROVED"
    assert report["criteria"]["C7"]["status"] == "PASS"
    assert report["rerun_requirements"], "report must state what a re-run must supply"
    evaluation = evaluate_threshold_set(
        {"candidate_components": 0, "run_status": "COMPLETED_EXPLORATORY_RANKING"},
        {"candidate_components": 2, "run_status": "EXPLORATORY_RANKING_ONLY"},
        target_components=0,
    )
    assert evaluation["criteria_c3_c4_pass"] is True
    assert evaluate_threshold_set(
        {"candidate_components": 1, "run_status": "COMPLETED_EXPLORATORY_RANKING"},
        {"candidate_components": 2, "run_status": "EXPLORATORY_RANKING_ONLY"},
        target_components=0,
    )["criteria_c3_c4_pass"] is False


def _valid_mask_comparison() -> dict:
    """Synthetic but well-formed C6 evidence (64-hex digests)."""
    return {
        "control_run": "FD-20 (47043789754)",
        "repeat_run": "FD-22 (47047299369)",
        "masks": {
            "GOFF_PR_P05023_A098_F016_BW4000_SH": "f4d4a86f0b32a7d44e17a612c46849169002650351d4c9c1d4939eb7922deabc",
            "GOFF_PR_P05023_D048_F074_BW2000_SH": "0e91b169cf5a392d95971670332fb500aa775711086686aa960d24c1a99a097f",
        },
        "masks_identical": True,
        "candidates_geojson_sha256": "800a04d918171e88011f72c93743a8551f90145a9fba2ff3ecde621fb36916d5",
        "candidates_geojson_sha_identical": True,
        "candidates_csv_sha256": "1f09687b7e061f6b19923b18247ae27fff510b2d9fbaffbe07de208fd1456208",
        "candidates_csv_sha_identical": True,
    }


def _report_with_c6(mask_comparison) -> dict:
    """A report whose C1-C5 and C7 all pass, differing only in C6."""
    from calibration.calibrate_flagging import calibration_report, control_metrics

    positive = control_metrics(_real_shaped_positive_summary(), label="positive")
    control = {"candidate_components": 0, "run_status": "COMPLETED_EXPLORATORY_RANKING"}
    return calibration_report(
        policy_version="2.0", science_revision="006d4cd",
        control=control, positive=positive,
        positive_floors={"detect_floor_mm_day": {"n": 1}},
        sensitivity=None, target_components=0,
        control_job={"job_id": "control"}, positive_job={"job_id": "positive"},
        mask_comparison=mask_comparison,
    )


def test_c6_pass_with_valid_sha_evidence() -> None:
    """C6 passes when valid SHA evidence records identical masks."""
    report = _report_with_c6(_valid_mask_comparison())
    assert report["criteria"]["C6"]["status"] == "PASS"
    assert report["criteria"]["C6"]["evidence"]["masks_identical"] is True


def test_c6_all_criteria_pass_keeps_formal_verdict_not_calibrated() -> None:
    """C1-C7 all passing is a criteria outcome, not the formal verdict.

    Anti-regression guard: the generator must never read CALIBRATED on
    the strength of the criteria alone. The formal verdict defaults to
    NOT_CALIBRATED and the policy stays UNCALIBRATED_EXPLORATORY.
    """
    report = _report_with_c6(_valid_mask_comparison())
    assert all(item["status"] == "PASS" for item in report["criteria"].values())
    assert report["criteria_status"] == "C1_C7_ALL_PASS"
    assert report["criteria_all_pass"] is True
    assert report["calibration_status"] == "NOT_CALIBRATED"
    assert report["formal_calibration_status"] == "NOT_CALIBRATED"
    assert report["flagging_policy_status"] == "UNCALIBRATED_EXPLORATORY"
    assert "Formal verdict: NOT_CALIBRATED" in report["scope_note"]
    assert "detection capability is unmeasured" in report["scope_note"]


def test_formal_calibrated_verdict_needs_explicit_decision_and_all_pass() -> None:
    """CALIBRATED is reachable only as an explicit formal decision."""
    from calibration.calibrate_flagging import calibration_report, control_metrics

    positive = control_metrics(_real_shaped_positive_summary(), label="positive")
    control = {"candidate_components": 0, "run_status": "COMPLETED_EXPLORATORY_RANKING"}
    common = dict(
        policy_version="2.0", science_revision="006d4cd",
        control=control, positive=positive,
        positive_floors={"detect_floor_mm_day": {"n": 1}},
        sensitivity=None, target_components=0,
        control_job={"job_id": "control"}, positive_job={"job_id": "positive"},
    )
    explicit = calibration_report(
        **common, mask_comparison=_valid_mask_comparison(),
        formal_calibration_status="CALIBRATED",
    )
    assert explicit["formal_calibration_status"] == "CALIBRATED"
    assert explicit["criteria_status"] == "C1_C7_ALL_PASS"
    # Without C6 evidence the criteria do not all pass, so an explicit
    # CALIBRATED verdict is refused instead of recorded.
    try:
        calibration_report(
            **common, mask_comparison=None,
            formal_calibration_status="CALIBRATED",
        )
    except ValueError:
        pass
    else:
        raise AssertionError("CALIBRATED without all criteria passing must fail")


def test_c6_not_run_without_evidence() -> None:
    """Without mask evidence C6 stays NOT_RUN and the verdict stays NOT_CALIBRATED."""
    report = _report_with_c6(None)
    assert report["criteria"]["C6"]["status"] == "NOT_RUN"
    assert report["criteria"]["C6"]["evidence"] is None
    assert report["criteria_status"] == "C1_C7_NOT_ALL_PASS"
    assert report["criteria_all_pass"] is False
    assert report["calibration_status"] == "NOT_CALIBRATED"


def test_c6_fail_when_masks_differ() -> None:
    """A recorded mask mismatch is a measured FAIL, not an unmeasured criterion."""
    evidence = _valid_mask_comparison()
    evidence["masks_identical"] = False
    report = _report_with_c6(evidence)
    assert report["criteria"]["C6"]["status"] == "FAIL"
    assert report["calibration_status"] == "NOT_CALIBRATED"


def test_c6_fail_when_candidates_not_reproduced() -> None:
    """Identical masks with unreproduced candidate outputs do not pass C6."""
    evidence = _valid_mask_comparison()
    evidence["candidates_csv_sha_identical"] = False
    report = _report_with_c6(evidence)
    assert report["criteria"]["C6"]["status"] == "FAIL"
    assert report["calibration_status"] == "NOT_CALIBRATED"


def test_c6_fail_on_malformed_evidence() -> None:
    """Malformed SHA evidence fails C6 with the reason stated, never passes."""
    bad_hex = _valid_mask_comparison()
    bad_hex["masks"] = {"GOFF_PR_P05023_A098_F016_BW4000_SH": "not-a-sha256"}
    report = _report_with_c6(bad_hex)
    assert report["criteria"]["C6"]["status"] == "FAIL"
    assert "malformed" in report["criteria"]["C6"]["evidence"]["reason"]
    assert report["calibration_status"] == "NOT_CALIBRATED"

    empty = _valid_mask_comparison()
    empty["masks"] = {}
    report = _report_with_c6(empty)
    assert report["criteria"]["C6"]["status"] == "FAIL"
    assert report["calibration_status"] == "NOT_CALIBRATED"


def _real_shaped_positive_summary() -> dict:
    """A screen summary shaped like real run output (run #16).

    The top-level status is COMPLETED_EXPLORATORY_RANKING while the
    per-series status is EXPLORATORY_RANKING_ONLY. That is the shape the
    C4 check used to reject.
    """
    return {
        "status": "COMPLETED_EXPLORATORY_RANKING",
        "flagging_policy": {"version": "2.0", "status": "UNCALIBRATED_EXPLORATORY"},
        "series": [
            {
                "series_id": "GOFF_PR_P05023_A098_F016_BW4000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "persistent_pixels_after_direction_gate": 120,
                "candidate_components": 3,
                "valid_union_pixels": 5000,
                "aoi_grid_pixels": 149164,
            },
            {
                "series_id": "GOFF_PR_P05023_D048_F074_BW2000_SH",
                "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
                "persistent_pixels_after_direction_gate": 0,
                "candidate_components": 0,
                "valid_union_pixels": 0,
                "aoi_grid_pixels": 149164,
            },
        ],
    }


def test_c4_accepts_real_top_level_status_with_exploratory_series() -> None:
    """C4 must pass for a real-shaped positive summary (the v2.0 C4 fix).

    Before the fix, evaluate_threshold_set and calibration_report required
    the positive run status to equal EXPLORATORY_RANKING_ONLY, which is the
    per-series status; real screen output carries the top-level status
    COMPLETED_EXPLORATORY_RANKING, so C4 could never be PASS from the code.
    """
    from calibration.calibrate_flagging import (
        calibration_report,
        control_metrics,
        evaluate_threshold_set,
    )

    positive = control_metrics(_real_shaped_positive_summary(), label="positive")
    assert positive["run_status"] == "COMPLETED_EXPLORATORY_RANKING"
    assert positive["candidate_components"] == 3
    control = {"candidate_components": 0, "run_status": "COMPLETED_EXPLORATORY_RANKING"}
    evaluation = evaluate_threshold_set(control, positive, target_components=0)
    assert evaluation["criterion_c4_pass"] is True
    assert evaluation["criteria_c3_c4_pass"] is True

    report = calibration_report(
        policy_version="2.0", science_revision="006d4cd",
        control=control, positive=positive, positive_floors={"detect_floor_mm_day": {"n": 1}},
        sensitivity=None, target_components=0,
        control_job={"job_id": "control"}, positive_job={"job_id": "positive"},
    )
    assert report["criteria"]["C4"]["status"] == "PASS"


def test_c4_rejects_completed_status_without_exploratory_series() -> None:
    """A COMPLETED top-level status alone is not retention (C4 fix guard).

    The fix accepts the top-level status only when at least one series is
    EXPLORATORY_RANKING_ONLY; a run whose series all lack temporal support
    retains nothing, even with a completed top-level status.
    """
    from calibration.calibrate_flagging import control_metrics, evaluate_threshold_set

    summary = _real_shaped_positive_summary()
    summary["series"][0]["status"] = "INSUFFICIENT_TEMPORAL_SUPPORT"
    positive = control_metrics(summary, label="positive")
    assert positive["candidate_components"] == 3  # components still counted
    control = {"candidate_components": 0, "run_status": "COMPLETED_EXPLORATORY_RANKING"}
    evaluation = evaluate_threshold_set(control, positive, target_components=0)
    assert evaluation["criterion_c4_pass"] is False
    assert evaluation["criteria_c3_c4_pass"] is False


def test_propose_control_polygons_synthetic() -> None:
    """Control proposal from synthetic terrain: single-ring, inside, valid."""
    from calibration.stable_ground_control import (
        propose_control_polygons,
        validate_control_polygon,
    )

    # 10x10 grid, 0.003-degree spacing, centred near (28.30, 85.50).
    terrain: list[dict[str, object]] = []
    for i in range(10):
        for j in range(10):
            terrain.append({
                "lat": 28.28 + i * 0.003,
                "lon": 85.48 + j * 0.003,
                "elev_m": 4000.0 + i * 10.0,
                "slope_deg": 30.0 + (i + j) % 10,
            })
    aoi_wkt = (
        "POLYGON((85.47 28.27, 85.47 28.32, 85.52 28.32, 85.52 28.27, 85.47 28.27))"
    )
    scars = [{"lat": 28.20, "lon": 85.40, "area_km2": 1.0}]
    proposals = propose_control_polygons(
        aoi_wkt, terrain, scars, [],
        scar_buffer_m=1000.0, river_buffer_m=500.0,
        min_cells=5, max_polygons=1,
    )
    assert len(proposals) == 1
    proposal = proposals[0]
    assert proposal["status"] == "PROPOSED"
    assert len(proposal["geometry"]["coordinates"]) == 1
    assert proposal["area_km2"] > 0
    assert validate_control_polygon(
        proposal["geometry"], aoi_wkt, terrain, scars, [],
    ) == []
    assert proposal["aoi_wkt"].startswith("POLYGON((")


def test_pair_threshold_uses_reader_floor_and_elapsed_days() -> None:
    identity = {
        "reference_date": "2026-06-20",
        "secondary_date": "2026-07-02",
    }
    threshold, floor = _pair_offset_threshold_m(
        {"stats": {"detect_floor_mm_day": 40.0}}, identity, 0.25,
    )
    assert floor == 40.0
    assert threshold == 0.48

    fallback_threshold, fallback_floor = _pair_offset_threshold_m(
        {"stats": {}}, identity, 0.25,
    )
    assert fallback_threshold == 0.25
    assert fallback_floor is None


# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Stage 2 — flagged-only velocity (P1-3)
# ---------------------------------------------------------------------------

from stage2.stage2_flagged_velocity import (
    run_stage2,
    validate_flagged_polygon,
)


def test_stage2_goff_rate_reflects_inside_patch_only(tmp_path: Path) -> None:
    """An opposite-sign patch outside the flag must not enter the rate."""
    rows = [
        _write_goff(tmp_path, "prod-goff-a", "20260620", "20260702", seed=1,
                    add_outside_patch=True),
        _write_goff(tmp_path, "prod-goff-b", "20260702", "20260714", seed=2,
                    add_outside_patch=True),
    ]
    out = run_stage2([_flagged_feature()], rows, tmp_path,
                     tmp_path / "stage2", _aoi_wkt())
    assert out["status"] == "COMPLETED"
    assert len(out["polygons"]) == 1
    goff = out["polygons"][0]["goff"][0]
    assert goff["status"] == "MEASURED"
    pooled = goff["pooled_interval_rate"]
    assert pooled is not None
    rate = pooled["rate_mm_day"]
    assert rate > 50.0, rate
    assert rate < 120.0, rate
    ci = pooled["ci_95pct_mm_day"]
    assert ci[0] > 0.0, ci
    assert pooled["standard_error_mm_day"] > 0.0
    # The outside patch is -1000 mm; if it leaked in, the median would
    # collapse toward zero or turn negative.
    assert goff["pairs"][0]["inside_range_median_mm"] > 900.0


def test_stage2_uncertainty_always_present_or_withheld(tmp_path: Path) -> None:
    rows = [
        _write_goff(tmp_path, "prod-goff-a", "20260620", "20260702", seed=3),
    ]
    out = run_stage2([_flagged_feature()], rows, tmp_path,
                     tmp_path / "stage2", _aoi_wkt())
    goff = out["polygons"][0]["goff"][0]
    assert goff["status"] == "MEASURED"
    for pair in goff["pairs"]:
        se = pair["interval_rate_standard_error_mm_day"]
        assert math.isfinite(se) and se > 0.0
        lo, hi = pair["interval_rate_95pct_ci_mm_day"]
        assert math.isfinite(lo) and math.isfinite(hi) and lo < hi
    pooled = goff["pooled_interval_rate"]
    assert pooled is not None
    assert math.isfinite(pooled["standard_error_mm_day"])
    assert pooled["standard_error_mm_day"] > 0.0


def test_stage2_noise_only_control_is_consistent_with_zero(tmp_path: Path) -> None:
    rows = [
        _write_goff(tmp_path, "prod-goff-a", "20260620", "20260702", seed=4,
                    add_patch=False),
        _write_goff(tmp_path, "prod-goff-b", "20260702", "20260714", seed=5,
                    add_patch=False),
    ]
    out = run_stage2([_flagged_feature()], rows, tmp_path,
                     tmp_path / "stage2", _aoi_wkt())
    goff = out["polygons"][0]["goff"][0]
    assert goff["status"] == "MEASURED"
    # The pooled rate is a magnitude, so it is non-negative by construction
    # and a noise-only rate is a small positive number, not zero. The signed
    # per-component medians are the quantities tested against zero.
    for pair in goff["pairs"]:
        for component, se_key in (
            ("relative_range_median_mm", "relative_range_standard_error_mm"),
            ("relative_azimuth_median_mm", "relative_azimuth_standard_error_mm"),
        ):
            value = pair[component]
            se = pair[se_key]
            assert abs(value) < 1.96 * se, (component, value, se)
    pooled = goff["pooled_interval_rate"]
    assert pooled is not None
    assert pooled["rate_mm_day"] < 1.0, pooled["rate_mm_day"]


def test_stage2_gunw_withheld_without_repeated_network(tmp_path: Path) -> None:
    rows = [
        _write_gunw(tmp_path, "prod-gunw-a", "20260620", "20260702", seed=6,
                    inside_offset_mm=12.0),
        _write_gunw(tmp_path, "prod-gunw-b", "20260702", "20260714", seed=7,
                    inside_offset_mm=12.0, frame="017"),
    ]
    out = run_stage2([_flagged_feature()], rows, tmp_path,
                     tmp_path / "stage2", _aoi_wkt())
    gunw = out["polygons"][0]["gunw"]
    assert gunw, "expected one GUNW series per frame"
    for series in gunw:
        assert series["status"].startswith("WITHHELD"), series
        assert not any(
            net.get("status") == "MEASURED" for net in series["networks"]
        )
        assert not any(
            "velocity_mm_day" in component
            for net in series["networks"]
            for component in net["components"]
        )


def test_stage2_gunw_ols_velocity_inside_only(tmp_path: Path) -> None:
    rows = [
        _write_gunw(tmp_path, "prod-gunw-a", "20260620", "20260702", seed=8,
                    inside_offset_mm=10.0, outside_offset_mm=-40.0),
        _write_gunw(tmp_path, "prod-gunw-b", "20260702", "20260714", seed=9,
                    inside_offset_mm=20.0, outside_offset_mm=-40.0),
        _write_gunw(tmp_path, "prod-gunw-c", "20260714", "20260726", seed=10,
                    inside_offset_mm=30.0, outside_offset_mm=-40.0),
        _write_gunw(tmp_path, "prod-gunw-d", "20260620", "20260714", seed=11,
                    inside_offset_mm=25.0, outside_offset_mm=-40.0),
    ]
    out = run_stage2([_flagged_feature()], rows, tmp_path,
                     tmp_path / "stage2", _aoi_wkt())
    gunw = out["polygons"][0]["gunw"][0]
    assert gunw["status"] == "MEASURED", gunw
    assert gunw["networks"]
    net = gunw["networks"][0]
    assert net["status"] == "MEASURED"
    assert net["components"]
    comp = net["components"][0]
    assert comp["status"] == "MEASURED"
    velocity = comp["velocity_mm_day"]
    # Cumulative roughly 0, 10, 30, 60 mm over 0, 12, 24, 36 days.
    assert 1.0 < velocity < 2.5, velocity
    assert comp["velocity_standard_error_mm_day"] > 0.0
    lo, hi = comp["velocity_95pct_ci_mm_day"]
    assert lo > 0.0, (lo, hi)
    assert len(comp["cumulative_mm"]) == 4


def test_stage2_mask_raster_contains_only_inside_pixels(tmp_path: Path) -> None:
    rows = [_write_goff(tmp_path, "prod-goff-a", "20260620", "20260702", seed=12)]
    out = run_stage2([_flagged_feature()], rows, tmp_path,
                     tmp_path / "stage2", _aoi_wkt())
    polygon = out["polygons"][0]
    assert polygon["mask_rasters"]
    mask_info = polygon["mask_rasters"][0]
    assert mask_info["sha256"]
    mask_path = tmp_path / "stage2" / mask_info["path"]
    assert mask_path.is_file()
    with rasterio.open(mask_path) as ds:
        mask = ds.read(1)
    assert mask[55, 60] == 1
    assert mask[15, 15] == 0
    assert set(np.unique(mask).tolist()) <= {0, 1, 255}


def test_stage2_no_flagged_polygons_measures_nothing(tmp_path: Path) -> None:
    out = run_stage2([], [], tmp_path, tmp_path / "stage2", _aoi_wkt())
    assert out["status"] == "NO_FLAGGED_POLYGONS"
    assert out["polygons"] == []


def test_stage2_flagged_polygon_contract_accepts_holes_and_multipolygons() -> None:
    """Contract 1.1: holes and multipolygons are valid flagged geometry.

    A holed polygon validates with its interior ring counted, and a
    multipolygon validates as two parts with one measurement over its
    union. A non-polygon geometry and an empty ring list are still
    rejected: those are validity failures, not geometry limitations.
    """
    holed = {
        "type": "Feature",
        "properties": {"candidate_id": "X"},
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]],
                [[0.2, 0.2], [0.8, 0.2], [0.8, 0.8], [0.2, 0.8], [0.2, 0.2]],
            ],
        },
    }
    validated = validate_flagged_polygon(holed["geometry"])
    assert validated["type"] == "Polygon"
    assert validated["part_count"] == 1
    assert validated["ring_count"] == 2
    assert validated["interior_ring_count"] == 1
    # Exterior 1° x 1° at the equator (12,363.68 km2) minus the
    # 0.6° x 0.6° hole (4,450.96 km2): the hole is subtracted, not added.
    assert validated["area_km2"] == pytest.approx(7912.72, rel=0.001)
    multi = {
        "type": "Feature",
        "properties": {"candidate_id": "Z"},
        "geometry": {
            "type": "MultiPolygon",
            "coordinates": [
                [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
                [[[2, 2], [3, 2], [3, 3], [2, 3], [2, 2]]],
            ],
        },
    }
    validated = validate_flagged_polygon(multi["geometry"])
    assert validated["type"] == "MultiPolygon"
    assert validated["part_count"] == 2
    assert validated["ring_count"] == 2
    assert validated["interior_ring_count"] == 0
    # Two 1° x 1° squares: the union area is their sum.
    assert validated["area_km2"] == pytest.approx(24727.37, rel=0.001)
    with pytest.raises(ValueError, match="POLYGON_OR_MULTIPOLYGON"):
        validate_flagged_polygon({"type": "Point", "coordinates": [0, 0]})
    with pytest.raises(ValueError, match="HAS_NO_RINGS"):
        validate_flagged_polygon({"type": "Polygon", "coordinates": []})


def test_stage2_rejects_unclosed_flagged_polygons() -> None:
    """An unclosed ring is still rejected: that is a validity check,
    not a geometry limitation."""
    unclosed = {
        "type": "Feature",
        "properties": {"candidate_id": "Y"},
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1]]],
        },
    }
    with pytest.raises(ValueError, match="MUST_BE_CLOSED"):
        validate_flagged_polygon(unclosed["geometry"])
    unclosed_multi = {
        "type": "Feature",
        "properties": {"candidate_id": "Y2"},
        "geometry": {
            "type": "MultiPolygon",
            "coordinates": [[[[0, 0], [1, 0], [1, 1], [0, 1]]]],
        },
    }
    with pytest.raises(ValueError, match="MUST_BE_CLOSED"):
        validate_flagged_polygon(unclosed_multi["geometry"])


def test_stage2_holed_polygon_excludes_hole_from_mask(tmp_path: Path) -> None:
    """A hole is excluded from the mask: patch pixels inside the hole
    contribute nothing, patch pixels outside it still do."""
    rows = [_write_goff(tmp_path, "prod-goff-a", "20260620", "20260702", seed=12)]
    plain = _flagged_feature()
    hole_ring = _pixel_rect_ring(52, 59, 57, 64)
    holed = {
        "type": "Feature",
        "properties": {
            "candidate_id": "GOFF_PR_P05023_A098_F016_BW4000_SH-C001",
            "series_id": "GOFF_PR_P05023_A098_F016_BW4000_SH",
        },
        "geometry": {
            "type": "Polygon",
            "coordinates": [plain["geometry"]["coordinates"][0], hole_ring],
        },
    }
    out = run_stage2([holed], rows, tmp_path, tmp_path / "stage2-holed", _aoi_wkt())
    polygon = out["polygons"][0]
    assert polygon["status"] == "MEASURED"
    assert polygon["flagged_geometry"]["ring_count"] == 2
    assert polygon["flagged_geometry"]["interior_ring_count"] == 1
    mask_info = polygon["mask_rasters"][0]
    with rasterio.open(tmp_path / "stage2-holed" / mask_info["path"]) as ds:
        mask = ds.read(1)
    # (55, 60) is inside the hole; (46, 51) is patch outside the hole.
    assert mask[55, 60] == 0
    assert mask[46, 51] == 1
    assert mask[15, 15] == 0
    # Area check: the holed mask is the plain mask minus exactly the
    # 7 x 7 = 49 hole pixels.
    plain_out = run_stage2([plain], rows, tmp_path, tmp_path / "stage2-plain", _aoi_wkt())
    plain_info = plain_out["polygons"][0]["mask_rasters"][0]
    with rasterio.open(tmp_path / "stage2-plain" / plain_info["path"]) as ds:
        plain_mask = ds.read(1)
    assert int(mask.sum()) == int(plain_mask.sum()) - 49
    # The rate survives losing 49 of 441 patch pixels: the median is
    # robust to the hole.
    pooled = out["polygons"][0]["goff"][0]["pooled_interval_rate"]
    assert pooled is not None
    assert 50.0 < pooled["rate_mm_day"] < 120.0, pooled


def test_stage2_multipolygon_measured_as_one_candidate(tmp_path: Path) -> None:
    """Two disjoint parts are one candidate: one id, one measurement
    over the union."""
    rows = [_write_goff(tmp_path, "prod-goff-a", "20260620", "20260702", seed=12)]
    plain = _flagged_feature()
    noise_ring = _pixel_rect_ring(10, 20, 10, 20)
    multi = {
        "type": "Feature",
        "properties": {
            "candidate_id": "GOFF_PR_P05023_A098_F016_BW4000_SH-C001",
            "series_id": "GOFF_PR_P05023_A098_F016_BW4000_SH",
        },
        "geometry": {
            "type": "MultiPolygon",
            "coordinates": [
                [plain["geometry"]["coordinates"][0]],
                [noise_ring],
            ],
        },
    }
    out = run_stage2([multi], rows, tmp_path, tmp_path / "stage2", _aoi_wkt())
    assert out["status"] == "COMPLETED"
    assert len(out["polygons"]) == 1
    polygon = out["polygons"][0]
    assert polygon["status"] == "MEASURED"
    assert polygon["flagged_geometry"]["type"] == "MultiPolygon"
    assert polygon["flagged_geometry"]["part_count"] == 2
    assert polygon["flagged_geometry"]["ring_count"] == 2
    assert polygon["flagged_geometry"]["interior_ring_count"] == 0
    assert len(polygon["goff"]) == 1
    pooled = polygon["goff"][0]["pooled_interval_rate"]
    assert pooled is not None
    # The patch (441 px near 1000 mm) dominates the median over the
    # union with the 100 px noise part, so the rate matches the
    # single-ring patch rate.
    assert 50.0 < pooled["rate_mm_day"] < 120.0, pooled
