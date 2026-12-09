"""Offline home-rate ordering: the proposal spec, pinned by tests.

The ordering implemented in tools/analysis/offline_home_rate_ordering.py is
the design target from the ranking proposal (home-series inverse-variance
pooled GOFF rate, mm/day, descending, with the four tie-breaks and the
missing-data rules). It is analysis-only: no production path imports it.

These tests pin the spec on synthetic fixtures:
- the pool rule (MEASURED/BELOW_FLOOR only, finite SE > 0);
- the ordering key and each of the four tie-breaks in order;
- the missing-data rule (unrated polygons last, in file order, marked);
- the per-home-series sub-orderings;
- leave-one-pair-out rank ranges;
- the recall-style metrics, and that they are undefined with no positives;
- the cross-track table (unmeasured series is null, never imputed).
"""

from __future__ import annotations

import json
import math

import pytest

from tools.analysis.offline_home_rate_ordering import (
    UNRANKED_MARK,
    cross_track_table,
    evaluate,
    loo_rank_ranges,
    order_rows,
    per_series_orderings,
    pool_interval_rates,
    rank_metrics,
)


def _row(cid, rate, se, n, pixels, file_index, series="S1", status="MEASURED"):
    pooled = None if rate is None else {"rate": rate, "se": se, "n": n}
    return {
        "file_index": file_index,
        "candidate_id": cid,
        "series_id": series,
        "status": status,
        "pixels_approx": pixels,
        "home_pooled": pooled,
        "per_series": {},
        "home_pairs_usable": [(rate, se)] * n if pooled else [],
    }


def _pair(rate, se, status="MEASURED"):
    return {
        "status": status,
        "interval_rate_mm_day": rate,
        "interval_rate_standard_error_mm_day": se,
    }


def test_pool_uses_measured_and_below_floor_only() -> None:
    pooled = pool_interval_rates(
        [
            _pair(100.0, 10.0, "MEASURED"),
            _pair(120.0, 10.0, "BELOW_FLOOR"),
            _pair(999.0, 1.0, "WITHHELD_NO_MEASURED_PAIRS"),
            _pair(888.0, 0.0, "MEASURED"),
            _pair(777.0, -5.0, "MEASURED"),
            {"status": "MEASURED", "interval_rate_mm_day": float("nan"),
             "interval_rate_standard_error_mm_day": 1.0},
        ]
    )
    assert pooled is not None
    assert pooled["n"] == 2
    # Equal weights: (100 + 120) / 2.
    assert pooled["rate"] == pytest.approx(110.0)
    assert pooled["se"] == pytest.approx(math.sqrt(1.0 / (2 / 100.0)))
    assert pooled["lo"] == pytest.approx(110.0 - 1.96 * pooled["se"])


def test_pool_returns_none_when_nothing_is_usable() -> None:
    assert pool_interval_rates([]) is None
    assert pool_interval_rates([_pair(100.0, 10.0, "WITHHELD_NO_MEASURED_PAIRS")]) is None
    assert pool_interval_rates([_pair(100.0, 0.0, "MEASURED")]) is None


def test_ordering_key_is_home_rate_descending() -> None:
    rows = [
        _row("C-slow", 10.0, 1.0, 4, 50, 1),
        _row("C-fast", 200.0, 1.0, 4, 50, 2),
        _row("C-mid", 100.0, 1.0, 4, 50, 3),
    ]
    ordered = order_rows(rows)
    assert [r["candidate_id"] for r in ordered] == ["C-fast", "C-mid", "C-slow"]
    assert [r["rank"] for r in ordered] == [1, 2, 3]
    assert all(not r["unranked"] for r in ordered)


def test_tie_breaks_apply_in_order() -> None:
    # Same rate: more usable pairs wins (tie-break 1).
    rows = [
        _row("C-few-pairs", 100.0, 1.0, 2, 99, 1),
        _row("C-many-pairs", 100.0, 1.0, 4, 10, 2),
    ]
    assert [r["candidate_id"] for r in order_rows(rows)] == [
        "C-many-pairs",
        "C-few-pairs",
    ]
    # Same rate and pairs: smaller SE wins (tie-break 2).
    rows = [
        _row("C-noisy", 100.0, 5.0, 4, 99, 1),
        _row("C-precise", 100.0, 1.0, 4, 10, 2),
    ]
    assert [r["candidate_id"] for r in order_rows(rows)] == ["C-precise", "C-noisy"]
    # Same rate, pairs, SE: larger pixels wins (tie-break 3).
    rows = [
        _row("C-small", 100.0, 1.0, 4, 10, 1),
        _row("C-large", 100.0, 1.0, 4, 99, 2),
    ]
    assert [r["candidate_id"] for r in order_rows(rows)] == ["C-large", "C-small"]
    # Fully tied: candidate ID ascending (tie-break 4).
    rows = [
        _row("C-b", 100.0, 1.0, 4, 50, 2),
        _row("C-a", 100.0, 1.0, 4, 50, 1),
    ]
    assert [r["candidate_id"] for r in order_rows(rows)] == ["C-a", "C-b"]


def test_unranked_polygons_last_in_file_order_and_marked() -> None:
    rows = [
        _row("C-rated-slow", 10.0, 1.0, 4, 50, 1),
        _row("C-unranked-first", None, None, 0, 99, 2, status="INVALID_FLAGGED_POLYGON"),
        _row("C-rated-fast", 200.0, 1.0, 4, 50, 3),
        _row("C-unranked-second", None, None, 0, 99, 4, status="INVALID_FLAGGED_POLYGON"),
    ]
    ordered = order_rows(rows)
    assert [r["candidate_id"] for r in ordered] == [
        "C-rated-fast",
        "C-rated-slow",
        "C-unranked-first",
        "C-unranked-second",
    ]
    assert [r["rank"] for r in ordered] == [1, 2, 3, 4]
    assert [r["unranked"] for r in ordered] == [False, False, True, True]
    # Unrated polygons are never zero-filled: they carry no rate at all.
    assert ordered[2]["home_pooled"] is None
    assert ordered[3]["home_pooled"] is None


def test_per_series_orderings_rank_within_the_home_series() -> None:
    rows = [
        _row("A-fast", 300.0, 1.0, 4, 10, 1, series="A098"),
        _row("D-fast", 200.0, 1.0, 2, 10, 2, series="D048"),
        _row("A-slow", 50.0, 1.0, 4, 10, 3, series="A098"),
        _row("D-unranked", None, None, 0, 10, 4, series="D048",
             status="INVALID_FLAGGED_POLYGON"),
    ]
    per_series = per_series_orderings(rows)
    assert [r["candidate_id"] for r in per_series["A098"]] == ["A-fast", "A-slow"]
    assert per_series["A098"][0]["in_series_rank"] == 1
    assert per_series["A098"][0]["home_rate_mm_day"] == pytest.approx(300.0)
    assert [r["candidate_id"] for r in per_series["D048"]] == ["D-fast", "D-unranked"]
    assert per_series["D048"][1]["unranked"] is True
    assert per_series["D048"][1]["unranked_mark"] == UNRANKED_MARK


def test_loo_rank_range_catches_a_fragile_top_candidate() -> None:
    # Two-pair candidate at rank 1 whose rate collapses when one pair drops.
    fragile = _row("C-fragile", 288.0, 4.0, 2, 19, 1)
    fragile["home_pairs_usable"] = [(280.0, 5.0), (300.0, 7.0)]
    steady = _row("C-steady", 150.0, 4.0, 4, 46, 2)
    steady["home_pairs_usable"] = [(150.0, 8.0)] * 4
    rows = [fragile, steady]
    ordered = order_rows([dict(r) for r in rows])
    loo = loo_rank_ranges(rows, ordered)
    # Dropping the 300 pair leaves the fragile candidate at 280, still rank 1;
    # dropping the 280 pair leaves it at 300, still rank 1: range is 1-1 here.
    assert loo["per_candidate"]["C-fragile"]["rank_min"] == 1
    assert loo["per_candidate"]["C-fragile"]["rank_max"] == 1
    assert loo["n_variants"] == 6
    # A truly fragile case: one pair carries the whole rate.
    fragile["home_pairs_usable"] = [(500.0, 5.0), (10.0, 5.0)]
    fragile["home_pooled"] = pool_interval_rates(
        [_pair(500.0, 5.0), _pair(10.0, 5.0)]
    )
    ordered = order_rows([dict(r) for r in rows])
    loo = loo_rank_ranges(rows, ordered)
    assert loo["per_candidate"]["C-fragile"]["rank_min"] == 1
    assert loo["per_candidate"]["C-fragile"]["rank_max"] == 2
    # Both polygons move by one position in the drop variant; the largest
    # single shift in the run is 1 (which polygon is recorded first is a tie).
    assert loo["max_rank_shift"]["shift"] == 1


def test_metrics_are_recall_style_and_undefined_without_positives() -> None:
    rows = [
        _row("C-1", 300.0, 1.0, 4, 10, 1),
        _row("C-2", 200.0, 1.0, 4, 10, 2),
        _row("C-pos", 100.0, 1.0, 4, 10, 3),
    ]
    ordered = order_rows(rows)
    metrics = rank_metrics(ordered, {"C-pos"})
    assert metrics["ranks_of_positives"] == [3]
    assert metrics["recall@1"] == 0.0
    assert metrics["recall@3"] == 1.0
    assert metrics["recall@5"] == 1.0
    assert metrics["precision@3"] == pytest.approx(1 / 3)
    assert metrics["mrr"] == pytest.approx(1 / 3)
    assert metrics["ndcg@5"] == pytest.approx(0.5)
    assert rank_metrics(ordered, set()) is None


def test_cross_track_table_never_imputes_an_unmeasured_series() -> None:
    rows = [
        _row("C-1", 300.0, 1.0, 4, 10, 1),
        _row("C-2", 200.0, 1.0, 4, 10, 2),
    ]
    rows[0]["per_series"] = {
        "A098": {"status": "MEASURED", "rate": 300.0, "se": 1.0, "n": 4},
        "D149": {"status": "WITHHELD_NO_MEASURED_PAIRS", "rate": None, "se": None, "n": 0},
    }
    rows[1]["per_series"] = {
        "A098": {"status": "MEASURED", "rate": 200.0, "se": 1.0, "n": 4},
        "D149": {"status": "WITHHELD_NO_MEASURED_PAIRS", "rate": None, "se": None, "n": 0},
    }
    table = cross_track_table(rows, ["C-1", "C-2"])
    assert table["candidates"]["C-1"]["ranks"]["A098"] == 1
    assert table["candidates"]["C-1"]["ranks"]["D149"] is None
    assert table["candidates"]["C-1"]["rates"]["D149"] is None
    assert table["candidates"]["C-1"]["n_measured"]["D149"] == 0
    assert table["cross_track_spearman"]["A098__vs__D149"]["rho"] is None
    assert table["cross_track_spearman"]["A098__vs__D149"]["n_pairs"] == 0


def test_evaluate_end_to_end_on_synthetic_run(tmp_path) -> None:
    stage2 = {
        "status": "COMPLETED",
        "contract_version": "1.1",
        "flagging_policy_version": "2.0",
        "science_revision": "006d4cd",
        "originating_job_id": "test-job",
        "polygons": [
            {
                "candidate_id": "S-C001",
                "series_id": "S",
                "status": "MEASURED",
                "goff": [
                    {
                        "series_key": ["PR", "048", "D", "074", "2000", "SH", "P05023"],
                        "status": "MEASURED",
                        "pairs": [_pair(200.0, 5.0), _pair(180.0, 5.0)],
                    }
                ],
            },
            {
                "candidate_id": "S-C002",
                "series_id": "S",
                "status": "INVALID_FLAGGED_POLYGON",
                "goff": [
                    {
                        "series_key": ["PR", "048", "D", "074", "2000", "SH", "P05023"],
                        "status": "WITHHELD_NO_MEASURED_PAIRS",
                        "pairs": [],
                    }
                ],
            },
        ],
    }
    candidates = {
        "features": [
            {"properties": {"candidate_id": "S-C001", "pixels_approx": 40,
                            "area_km2_approx": 0.25}},
            {"properties": {"candidate_id": "S-C002", "pixels_approx": 60,
                            "area_km2_approx": 0.38}},
        ]
    }
    stage2_path = tmp_path / "stage2-result.json"
    candidates_path = tmp_path / "candidates.geojson"
    stage2_path.write_text(json.dumps(stage2), encoding="utf-8")
    candidates_path.write_text(json.dumps(candidates), encoding="utf-8")
    result = evaluate(stage2_path, candidates_path, "SYNTH", ["S-C001"], ["S-C001"])
    assert result["n_candidates"] == 2
    assert result["n_rated"] == 1
    assert result["n_unranked"] == 1
    assert result["ordering"][0]["candidate_id"] == "S-C001"
    assert result["ordering"][0]["home_rate_mm_day"] == pytest.approx(190.0)
    assert result["ordering"][1]["candidate_id"] == "S-C002"
    assert result["ordering"][1]["unranked"] is True
    assert result["ordering"][1]["unranked_mark"] == UNRANKED_MARK
    assert result["metrics_labelling_A"]["ranks_of_positives"] == [1]
    assert result["pixels_available"] is True
    assert result["pre_registration"] == "candidate-ranking-pre-registration-v1.0"
