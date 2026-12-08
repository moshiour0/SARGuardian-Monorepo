"""Tests for the observability state machine (round 27, problem 8).

Run from engines/find-displacements:  python -m pytest tools/tests/test_observability.py -q
or standalone:  python tools/tests/test_observability.py

Stored screen summaries used (series fields recorded as literals from
the run artifacts; no local paths are read):

- FD-23 Langtang: 46 candidates -> FLAGGED_CANDIDATE
- FD-24 Budhi: 13 candidates -> FLAGGED_CANDIDATE
- FD-25 Spitze: 0 candidates, 2 testable series
  -> NO_CANDIDATE_ADEQUATE_OBSERVABILITY
- FD-26 Brienz: 0 candidates, 4 testable series (the two BW2000 series
  have 1 pair each) -> NO_CANDIDATE_ADEQUATE_OBSERVABILITY
- FD-27 FD-24 re-run: 13 candidates -> FLAGGED_CANDIDATE
- FD-28 Budhi corrected: 1 candidate -> FLAGGED_CANDIDATE
Synthetic cases cover INSUFFICIENT_OBSERVABILITY (all series
single-pair) and PROCESSING_FAILED (non-completed top-level status).
Three wiring tests run the real screen function and assert the
``observability`` field is attached to the returned summary and to
the written screen-summary.json. Two further tests cover the
aggregate failed-screen fallback: a SCREEN_FAILED-shaped dict
derives PROCESSING_FAILED, and the fallback wiring markers are
present in aggregate_aoi_run.py.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from tools.aoi_wide_displacement_screen import run_aoi_wide_screen  # noqa: E402
from tools.observability import (  # noqa: E402
    FLAGGED_CANDIDATE,
    INSUFFICIENT_OBSERVABILITY,
    NO_CANDIDATE_ADEQUATE_OBSERVABILITY,
    PROCESSING_FAILED,
    derive_observability_state,
)
from test_aoi_wide_displacement_screen import _aoi_wkt, _write_goff  # noqa: E402

# Series fields copied verbatim from the stored screen-summary.json of
# each run (only the fields derive_observability_state reads).
STORED_SUMMARIES = {
    "FD-23": {"status": "COMPLETED_EXPLORATORY_RANKING", "candidate_count": 46, "series": [
        {
                "series_id": "GOFF_PR_P05023_D048_F074_BW2000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 2,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 121218,
                "candidate_components": 13
        },
        {
                "series_id": "GOFF_PR_P05023_D048_F074_BW4000_SH",
                "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
                "pair_count": 1,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 121628,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_A098_F016_BW4000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 4,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 140196,
                "candidate_components": 33
        },
        {
                "series_id": "GOFF_PR_X05026_A098_F016_BW4000_SH",
                "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
                "pair_count": 1,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 124185,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_D149_F074_BW2000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 2,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 12787,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_D149_F074_BW4000_SH",
                "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
                "pair_count": 1,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 14440,
                "candidate_components": 0
        }
]},
    "FD-24": {"status": "COMPLETED_EXPLORATORY_RANKING", "candidate_count": 13, "series": [
        {
                "series_id": "GOFF_PR_P05023_D048_F074_BW2000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 3,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 9657,
                "candidate_components": 5
        },
        {
                "series_id": "GOFF_PR_P05023_D048_F074_BW4000_SH",
                "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
                "pair_count": 1,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 8353,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_A098_F016_BW4000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 4,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 10307,
                "candidate_components": 2
        },
        {
                "series_id": "GOFF_PR_P05023_D149_F074_BW2000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 4,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 10091,
                "candidate_components": 6
        },
        {
                "series_id": "GOFF_PR_P05023_D149_F074_BW4000_SH",
                "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
                "pair_count": 1,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 8467,
                "candidate_components": 0
        }
]},
    "FD-25": {"status": "COMPLETED_EXPLORATORY_RANKING", "candidate_count": 0, "series": [
        {
                "series_id": "GOFF_PR_P05023_D037_F065_BW4000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 2,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 1940,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_A072_F025_BW4000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 3,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 1778,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_D138_F065_BW2000_SH",
                "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
                "pair_count": 1,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 1950,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_A144_F025_BW4000_SH",
                "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
                "pair_count": 1,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 1909,
                "candidate_components": 0
        }
]},
    "FD-26": {"status": "COMPLETED_EXPLORATORY_RANKING", "candidate_count": 0, "series": [
        {
                "series_id": "GOFF_PR_P05023_D037_F065_BW4000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 3,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 9874,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_A043_F025_BW2000_SH",
                "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
                "pair_count": 1,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 10078,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_A043_F025_BW4000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 3,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 10117,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_D109_F065_BW2000_SH",
                "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
                "pair_count": 1,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 7819,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_D109_F065_BW4000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 2,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 9865,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_A144_F025_BW4000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 4,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 10163,
                "candidate_components": 0
        }
]},
    "FD-27": {"status": "COMPLETED_EXPLORATORY_RANKING", "candidate_count": 13, "series": [
        {
                "series_id": "GOFF_PR_P05023_D048_F074_BW2000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 3,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 9657,
                "candidate_components": 5
        },
        {
                "series_id": "GOFF_PR_P05023_D048_F074_BW4000_SH",
                "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
                "pair_count": 1,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 8353,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_A098_F016_BW4000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 4,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 10307,
                "candidate_components": 2
        },
        {
                "series_id": "GOFF_PR_P05023_D149_F074_BW2000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 4,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 10091,
                "candidate_components": 6
        },
        {
                "series_id": "GOFF_PR_P05023_D149_F074_BW4000_SH",
                "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
                "pair_count": 1,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 8467,
                "candidate_components": 0
        }
]},
    "FD-28": {"status": "COMPLETED_EXPLORATORY_RANKING", "candidate_count": 1, "series": [
        {
                "series_id": "GOFF_PR_P05023_D048_F074_BW2000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 3,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 1417,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_D048_F074_BW4000_SH",
                "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
                "pair_count": 1,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 1282,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_A098_F016_BW4000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 4,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 1348,
                "candidate_components": 1
        },
        {
                "series_id": "GOFF_PR_P05023_D149_F074_BW2000_SH",
                "status": "EXPLORATORY_RANKING_ONLY",
                "pair_count": 4,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 1559,
                "candidate_components": 0
        },
        {
                "series_id": "GOFF_PR_P05023_D149_F074_BW4000_SH",
                "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
                "pair_count": 1,
                "minimum_pairs_for_persistence": 2,
                "valid_union_pixels": 1269,
                "candidate_components": 0
        }
]},
}


def test_fd23_flagged():
    s = derive_observability_state(STORED_SUMMARIES["FD-23"])
    assert s["state"] == FLAGGED_CANDIDATE and s["candidate_count"] == 46


def test_fd24_flagged():
    s = derive_observability_state(STORED_SUMMARIES["FD-24"])
    assert s["state"] == FLAGGED_CANDIDATE and s["candidate_count"] == 13


def test_fd25_no_candidate_adequate():
    s = derive_observability_state(STORED_SUMMARIES["FD-25"])
    assert s["state"] == NO_CANDIDATE_ADEQUATE_OBSERVABILITY
    assert s["candidate_count"] == 0 and s["testable_series"] == 2


def test_fd26_no_candidate_adequate():
    s = derive_observability_state(STORED_SUMMARIES["FD-26"])
    assert s["state"] == NO_CANDIDATE_ADEQUATE_OBSERVABILITY
    assert s["candidate_count"] == 0 and s["testable_series"] == 4


def test_fd27_flagged():
    s = derive_observability_state(STORED_SUMMARIES["FD-27"])
    assert s["state"] == FLAGGED_CANDIDATE and s["candidate_count"] == 13


def test_fd28_flagged():
    s = derive_observability_state(STORED_SUMMARIES["FD-28"])
    assert s["state"] == FLAGGED_CANDIDATE and s["candidate_count"] == 1


def test_insufficient_single_pair_only():
    s = derive_observability_state({
        "status": "COMPLETED_EXPLORATORY_RANKING",
        "candidate_count": 0,
        "series": [
            {"series_id": "S1", "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
             "pair_count": 1, "valid_union_pixels": 5000,
             "candidate_components": 0},
            {"series_id": "S2", "status": "INSUFFICIENT_TEMPORAL_SUPPORT",
             "pair_count": 1, "valid_union_pixels": 0,
             "candidate_components": 0},
        ],
    })
    assert s["state"] == INSUFFICIENT_OBSERVABILITY


def test_processing_failed():
    s = derive_observability_state({
        "status": "FAILED", "candidate_count": 0, "series": []})
    assert s["state"] == PROCESSING_FAILED


def test_failed_screen_fallback_dict_reports_processing_failed():
    # The SCREEN_FAILED fallback dict built by aggregate_aoi_run.py
    # when run_aoi_wide_screen raises.
    s = derive_observability_state({
        "schema_version": "sarguardian-find-displacements-aoi-screen/1.0",
        "status": "SCREEN_FAILED",
        "purpose": "FIND_DISPLACEMENTS_AOI_WIDE",
        "target_required": False,
        "target_coordinates_used": False,
        "candidate_count": 0,
        "candidate_features": [],
        "error": "ValueError:synthetic",
        "warnings": ["The AOI-wide candidate scan failed; this must not be interpreted as no displacement."],
    })
    assert s["state"] == PROCESSING_FAILED


def test_aggregate_fallback_carries_observability():
    # Source-level wiring check (same pattern as
    # test_stage2_is_wired_after_the_screen_and_fail_closed): the
    # aggregate derives observability for the failed-screen fallback,
    # since a normally completed screen already carries it from
    # run_aoi_wide_screen.
    source = (Path(__file__).resolve().parents[1] / "aggregate_aoi_run.py").read_text(encoding="utf-8")
    assert "from tools.observability import derive_observability_state" in source
    assert 'if "observability" not in aoi_wide_screen:' in source
    assert 'aoi_wide_screen["observability"] = derive_observability_state(aoi_wide_screen)' in source


def _run_screen(tmp_path: Path, rows: list[dict], **kwargs) -> dict:
    out_dir = tmp_path / "aoi-wide-displacement-screen"
    result = run_aoi_wide_screen(rows, tmp_path, out_dir, _aoi_wkt(), **kwargs)
    written = json.loads((out_dir / "screen-summary.json").read_text(encoding="utf-8"))
    assert written["observability"] == result["observability"]
    return result


def test_wired_screen_flagged_run_reports_flagged_candidate(tmp_path: Path):
    rows = [
        _write_goff(tmp_path, "GOFF-001", "20260620", "20260702", seed=1),
        _write_goff(tmp_path, "GOFF-003", "20260702", "20260714", seed=2),
    ]
    result = _run_screen(
        tmp_path, rows,
        local_window_px=41, direction_window_px=5, minimum_offset_anomaly_m=0.25,
        minimum_robust_z=4.0, minimum_directional_coherence=0.75,
        minimum_pairs=2, minimum_component_pixels=10,
    )
    assert result["status"] == "COMPLETED_EXPLORATORY_RANKING"
    assert result["candidate_count"] >= 1
    assert result["observability"]["state"] == FLAGGED_CANDIDATE
    assert result["observability"]["candidate_count"] == result["candidate_count"]


def test_wired_screen_no_candidate_reports_adequate_observability(tmp_path: Path):
    rows = [
        _write_goff(tmp_path, "GOFF-001", "20260620", "20260702", seed=1, low_quality_patch=True),
        _write_goff(tmp_path, "GOFF-003", "20260702", "20260714", seed=2, low_quality_patch=True),
    ]
    result = _run_screen(tmp_path, rows)
    assert result["candidate_count"] == 0
    assert result["observability"]["state"] == NO_CANDIDATE_ADEQUATE_OBSERVABILITY
    assert result["observability"]["testable_series"] >= 1


def test_wired_screen_single_pair_reports_processing_failed(tmp_path: Path):
    row = _write_goff(tmp_path, "GOFF-001", "20260620", "20260702")
    result = _run_screen(tmp_path, [row])
    assert result["status"] == "INSUFFICIENT_TEMPORAL_SUPPORT"
    assert result["candidate_count"] == 0
    assert result["observability"]["state"] == PROCESSING_FAILED


if __name__ == "__main__":
    import tempfile

    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_") and callable(v)]
    for t in tests:
        if "tmp_path" in t.__code__.co_varnames:
            with tempfile.TemporaryDirectory() as td:
                t(Path(td))
        else:
            t()
        print(f"PASS {t.__name__}")
    print(f"{len(tests)} tests passed")
