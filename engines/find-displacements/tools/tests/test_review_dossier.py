"""D6 evidence dossier + D7 review record (MD Part 9).

The dossier assembler reads real run artifacts (stage2-result.json,
candidates.geojson, screen-summary.json, aoi-run-summary.json) and builds
the MD minimum evidence record for one candidate. The review record moves
one candidate through NEW -> QUEUED -> UNDER_REVIEW -> NEEDS_MORE_DATA ->
ESCALATED -> CLOSED, recording every transition with reviewer and note.

These tests use small synthetic artifacts in tmp_path: they pin the field
set, the honest nulls (nothing invented for missing data), the ranking
explanation, and the transition rules.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.review_dossier import (
    ALLOWED_TRANSITIONS,
    RANKING_EXPLANATION_GENERIC,
    REVIEW_STATES,
    assemble_dossier,
    load_review_record,
    new_review_record,
    save_review_record,
    transition,
)


def _pair(product_id="GOFF-001", status="MEASURED", rate=142.42, se=3.94,
          floor=9.2):
    return {
        "product_id": product_id,
        "granule_name": "NISAR_L2_PR_GOFF_EXAMPLE_P05023",
        "reference_date": "20260629",
        "secondary_date": "20260711",
        "span_days": 12,
        "source_sha256": "a" * 64,
        "reader_detect_floor_mm_day": floor,
        "status": status,
        "interval_rate_mm_day": rate,
        "interval_rate_standard_error_mm_day": se,
        "inside_pixels": 46,
        "background_pixels": 100000,
    }


def _stage2():
    return {
        "schema_version": "sarguardian-stage2-flagged-velocity/1.1",
        "status": "COMPLETED",
        "contract_version": "1.1",
        "flagging_policy_version": "2.0",
        "science_revision": "006d4cd",
        "originating_job_id": "job-123",
        "limits": ["No three-dimensional displacement is inferred."],
        "warnings": [],
        "rejected_products": [],
        "polygons": [
            {
                "candidate_id": "S-C001",
                "series_id": "GOFF_PR_P05023_A098_F016_BW4000_SH",
                "status": "MEASURED",
                "flagged_geometry": {
                    "type": "Polygon",
                    "coordinates": [[[85.5, 28.2], [85.6, 28.2],
                                     [85.6, 28.3], [85.5, 28.3], [85.5, 28.2]]],
                },
                "flagging_policy_version": "2.0",
                "mask_rasters": [],
                "goff": [
                    {
                        "family": "GOFF",
                        "estimator": "per-pair relative median",
                        "status": "MEASURED",
                        "series_key": ["PR", "098", "A", "016", "4000", "SH", "P05023"],
                        "pairs": [_pair(), _pair("GOFF-002", "BELOW_FLOOR", 5.0, 1.0)],
                    }
                ],
                "gunw": [
                    {
                        "family": "GUNW",
                        "estimator": "line-of-sight OLS velocity",
                        "status": "WITHHELD_NO_COMPATIBLE_REPEATED_NETWORK",
                        "series_key": ["PR", "098", "A", "016", "4000", "SH", "P05023"],
                        "pairs": [],
                    }
                ],
            },
            {
                "candidate_id": "S-C002",
                "series_id": "GOFF_PR_P05023_A098_F016_BW4000_SH",
                "status": "INVALID_FLAGGED_POLYGON",
                "flagged_geometry": {"type": "Polygon", "coordinates": []},
                "flagging_policy_version": "2.0",
                "mask_rasters": [],
                "goff": [
                    {
                        "family": "GOFF",
                        "estimator": "per-pair relative median",
                        "status": "WITHHELD_NO_MEASURED_PAIRS",
                        "series_key": ["PR", "098", "A", "016", "4000", "SH", "P05023"],
                        "pairs": [],
                    }
                ],
                "gunw": [],
            },
        ],
    }


def _candidates():
    return {
        "features": [
            {
                "properties": {
                    "candidate_id": "S-C001",
                    "series_id": "GOFF_PR_P05023_A098_F016_BW4000_SH",
                    "pixels_approx": 46,
                    "area_km2_approx": 0.294,
                    "pairs_with_candidate": 4,
                    "pair_persistence_median": 4,
                    "pair_persistence_max": 4,
                    "mean_cross_pair_directional_coherence": 0.98,
                }
            },
            {
                "properties": {
                    "candidate_id": "S-C002",
                    "series_id": "GOFF_PR_P05023_A098_F016_BW4000_SH",
                    "pixels_approx": 18,
                    "area_km2_approx": 0.115,
                    "pairs_with_candidate": 2,
                    "pair_persistence_median": 2,
                    "pair_persistence_max": 2,
                    "mean_cross_pair_directional_coherence": 0.9,
                }
            },
        ]
    }


@pytest.fixture()
def artifacts(tmp_path):
    stage2_path = tmp_path / "stage2-result.json"
    candidates_path = tmp_path / "candidates.geojson"
    screen_path = tmp_path / "screen-summary.json"
    run_path = tmp_path / "aoi-run-summary.json"
    stage2_path.write_text(json.dumps(_stage2()), encoding="utf-8")
    candidates_path.write_text(json.dumps(_candidates()), encoding="utf-8")
    screen_path.write_text(
        json.dumps(
            {
                "status": "COMPLETED_EXPLORATORY_RANKING",
                "observability": {
                    "state": "FLAGGED_CANDIDATE",
                    "reason": "1 candidate.",
                },
            }
        ),
        encoding="utf-8",
    )
    run_path.write_text(
        json.dumps(
            {
                "run_id": 47095445346,
                "status": "PASS",
                "candidate_list_order": {
                    "rule": "Stage 1 component-size order within each series block (largest first)",
                    "series_blocks": ["GOFF_PR_P05023_A098_F016_BW4000_SH"],
                    "is_priority_order": False,
                    "note": "Run-specific note.",
                },
            }
        ),
        encoding="utf-8",
    )
    return stage2_path, candidates_path, screen_path, run_path


def test_dossier_carries_the_md_minimum_evidence_record(artifacts) -> None:
    stage2_path, candidates_path, screen_path, run_path = artifacts
    dossier = assemble_dossier(
        stage2_path, candidates_path, "S-C001",
        screen_summary_path=screen_path, run_summary_path=run_path,
        validation_links=["https://example.invalid/validation"],
    )
    assert dossier["candidate_id"] == "S-C001"
    assert dossier["run_id"] == 47095445346
    assert dossier["originating_job_id"] == "job-123"
    assert dossier["geometry"]["type"] == "Polygon"
    assert dossier["geometry_crs"].startswith("EPSG:4326")
    assert dossier["area_km2"] == pytest.approx(0.294)
    assert dossier["pixels_approx"] == 46
    assert dossier["flagging_policy_version"] == "2.0"
    assert dossier["stage2_contract_version"] == "1.1"
    assert dossier["science_revision"] == "006d4cd"
    assert dossier["workflow_run_id"] == 47095445346
    # Products: granule identities and acquisition dates per pair.
    goff = dossier["products"]["goff"][0]
    assert goff["status"] == "MEASURED"
    assert len(goff["pairs"]) == 2
    assert goff["pairs"][0]["granule_name"] == "NISAR_L2_PR_GOFF_EXAMPLE_P05023"
    assert goff["pairs"][0]["reference_date"] == "20260629"
    assert goff["pairs"][0]["secondary_date"] == "20260711"
    assert goff["pairs"][0]["reader_detect_floor_mm_day"] == pytest.approx(9.2)
    # Measurements: home pooled rate with units and uncertainty.
    assert dossier["measurements"]["home_series"] == "GOFF_PR_P05023_A098_F016_BW4000_SH"
    assert dossier["measurements"]["home_pooled_units"] == "mm/day"
    assert dossier["measurements"]["home_pooled"]["usable_pair_count"] == 2
    assert dossier["measurements"]["home_pooled"]["rate_mm_day"] > 0
    # Pair count and persistence.
    assert dossier["pair_count_and_persistence"]["pairs_with_candidate"] == 4
    assert dossier["pair_count_and_persistence"]["pair_persistence_median"] == 4
    assert dossier["pair_count_and_persistence"][
        "mean_cross_pair_directional_coherence"] == pytest.approx(0.98)
    # Observability, validation links, limitations, review status.
    assert dossier["data_quality_and_observability"]["observability"]["state"] == "FLAGGED_CANDIDATE"
    assert dossier["validation_links"] == ["https://example.invalid/validation"]
    assert dossier["limitations"] == ["No three-dimensional displacement is inferred."]
    assert dossier["review_status"] == "NEW"


def test_dossier_ranking_explanation_is_size_order_not_priority(artifacts) -> None:
    stage2_path, candidates_path, screen_path, run_path = artifacts
    dossier = assemble_dossier(
        stage2_path, candidates_path, "S-C001",
        screen_summary_path=screen_path, run_summary_path=run_path,
    )
    explanation = dossier["ranking_explanation"]
    assert explanation["is_priority_order"] is False
    assert explanation["note"] == "Run-specific note."
    assert "No rank" in explanation["statement"]
    assert "risk probability" in explanation["statement"]


def test_dossier_without_run_summary_uses_generic_note_and_honest_nulls(artifacts) -> None:
    stage2_path, candidates_path, screen_path, _ = artifacts
    dossier = assemble_dossier(
        stage2_path, candidates_path, "S-C001", screen_summary_path=screen_path
    )
    assert dossier["run_id"] is None
    assert dossier["workflow_run_id"] is None
    assert dossier["workflow_run_id_note"] is not None
    assert dossier["ranking_explanation"]["note"] == RANKING_EXPLANATION_GENERIC
    assert dossier["validation_links"] == []
    assert dossier["validation_links_note"] is not None
    # Availability dates are not invented.
    for series in dossier["products"]["goff"]:
        for pair in series["pairs"]:
            assert pair["availability_date"] is None
            assert pair["availability_note"] is not None


def test_dossier_assembles_for_an_invalid_polygon_without_a_rate(artifacts) -> None:
    stage2_path, candidates_path, screen_path, run_path = artifacts
    dossier = assemble_dossier(
        stage2_path, candidates_path, "S-C002",
        screen_summary_path=screen_path, run_summary_path=run_path,
    )
    assert dossier["measurements"]["status"] == "INVALID_FLAGGED_POLYGON"
    assert dossier["measurements"]["home_pooled"] is None
    assert dossier["pair_count_and_persistence"]["usable_home_pairs"] == 0
    assert dossier["products"]["gunw"] == []


def test_dossier_derives_observability_for_pre_pr32_screen_summaries(tmp_path) -> None:
    # FD-23's retained screen summary predates the observability field
    # (PR #32); the dossier derives it with the same function the pipeline
    # uses and says so, instead of recording null.
    stage2_path = tmp_path / "stage2-result.json"
    candidates_path = tmp_path / "candidates.geojson"
    screen_path = tmp_path / "screen-summary.json"
    stage2_path.write_text(json.dumps(_stage2()), encoding="utf-8")
    candidates_path.write_text(json.dumps(_candidates()), encoding="utf-8")
    screen_path.write_text(
        json.dumps(
            {
                "status": "COMPLETED_EXPLORATORY_RANKING",
                "candidate_count": 1,
                "series": [
                    {
                        "series_id": "GOFF_PR_P05023_A098_F016_BW4000_SH",
                        "status": "EXPLORATORY_RANKING_ONLY",
                        "pair_count": 4,
                        "minimum_pairs_for_persistence": 2,
                        "valid_union_pixels": 1000,
                        "candidate_components": 1,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    dossier = assemble_dossier(
        stage2_path, candidates_path, "S-C001", screen_summary_path=screen_path
    )
    quality = dossier["data_quality_and_observability"]
    assert quality["observability"]["state"] == "FLAGGED_CANDIDATE"
    assert quality["observability_derived"] is True
    assert quality["observability_derived_note"] is not None


def test_dossier_rejects_an_unknown_candidate(artifacts) -> None:
    stage2_path, candidates_path, _, _ = artifacts
    with pytest.raises(ValueError, match="not found"):
        assemble_dossier(stage2_path, candidates_path, "S-C999")


def test_review_states_and_allowed_transitions() -> None:
    assert REVIEW_STATES == (
        "NEW", "QUEUED", "UNDER_REVIEW", "NEEDS_MORE_DATA", "ESCALATED", "CLOSED",
    )
    assert ALLOWED_TRANSITIONS["NEW"] == {"QUEUED"}
    assert ALLOWED_TRANSITIONS["QUEUED"] == {"UNDER_REVIEW"}
    assert ALLOWED_TRANSITIONS["UNDER_REVIEW"] == {"NEEDS_MORE_DATA", "ESCALATED", "CLOSED"}
    assert ALLOWED_TRANSITIONS["NEEDS_MORE_DATA"] == {"UNDER_REVIEW", "ESCALATED"}
    assert ALLOWED_TRANSITIONS["ESCALATED"] == {"UNDER_REVIEW", "CLOSED"}
    assert ALLOWED_TRANSITIONS["CLOSED"] == set()


def test_review_record_happy_path_and_history() -> None:
    record = new_review_record("S-C001", run_id=47095445346, at_utc="2026-12-10T00:00:00Z")
    assert record["state"] == "NEW"
    assert len(record["history"]) == 1
    transition(record, "QUEUED", reviewer="A. Reviewer", note="Queued for triage.",
               at_utc="2026-12-10T01:00:00Z")
    transition(record, "UNDER_REVIEW", reviewer="A. Reviewer", note="Reviewing.",
               at_utc="2026-12-10T02:00:00Z")
    transition(record, "NEEDS_MORE_DATA", reviewer="A. Reviewer",
               note="Need the optical check.", at_utc="2026-12-10T03:00:00Z")
    transition(record, "UNDER_REVIEW", reviewer="A. Reviewer", note="Optical check in.",
               at_utc="2026-12-10T04:00:00Z")
    transition(record, "CLOSED", reviewer="A. Reviewer", note="No action; ice flow.",
               at_utc="2026-12-10T05:00:00Z")
    assert record["state"] == "CLOSED"
    assert [h["state"] for h in record["history"]] == [
        "NEW", "QUEUED", "UNDER_REVIEW", "NEEDS_MORE_DATA", "UNDER_REVIEW", "CLOSED",
    ]
    assert all(h["reviewer"] == "A. Reviewer" for h in record["history"][1:])
    assert all(h["at_utc"] for h in record["history"])


def test_review_record_rejects_invalid_transitions_and_records_nothing() -> None:
    record = new_review_record("S-C001")
    with pytest.raises(ValueError, match="not allowed: NEW -> CLOSED"):
        transition(record, "CLOSED", reviewer="A. Reviewer", note="Skip ahead.")
    assert record["state"] == "NEW"
    assert len(record["history"]) == 1
    with pytest.raises(ValueError, match="not allowed: NEW -> UNDER_REVIEW"):
        transition(record, "UNDER_REVIEW", reviewer="A. Reviewer", note="Skip queue.")
    assert len(record["history"]) == 1
    with pytest.raises(ValueError, match="unknown review state"):
        transition(record, "DONE", reviewer="A. Reviewer", note="No such state.")
    assert len(record["history"]) == 1


def test_review_record_requires_reviewer_and_note() -> None:
    record = new_review_record("S-C001")
    with pytest.raises(ValueError, match="reviewer name is required"):
        transition(record, "QUEUED", reviewer=" ", note="Queued.")
    with pytest.raises(ValueError, match="a note is required"):
        transition(record, "QUEUED", reviewer="A. Reviewer", note="  ")
    assert record["state"] == "NEW"


def test_review_record_closed_is_terminal() -> None:
    record = new_review_record("S-C001")
    for state in ("QUEUED", "UNDER_REVIEW", "CLOSED"):
        transition(record, state, reviewer="A. Reviewer", note=f"To {state}.")
    with pytest.raises(ValueError, match="not allowed: CLOSED -> UNDER_REVIEW"):
        transition(record, "UNDER_REVIEW", reviewer="A. Reviewer", note="Reopen.")
    assert record["state"] == "CLOSED"


def test_review_record_save_load_round_trip(tmp_path) -> None:
    record = new_review_record("S-C001", run_id=47095445346)
    transition(record, "QUEUED", reviewer="A. Reviewer", note="Queued.")
    path = tmp_path / "review-record.json"
    save_review_record(path, record)
    loaded = load_review_record(path)
    assert loaded == record
    assert loaded["state"] == "QUEUED"


def test_load_review_record_rejects_bad_schema(tmp_path) -> None:
    path = tmp_path / "review-record.json"
    path.write_text(json.dumps({"schema_version": "other/9.9", "state": "NEW",
                                "history": [{"state": "NEW"}]}), encoding="utf-8")
    with pytest.raises(ValueError, match="not a sarguardian-review-record"):
        load_review_record(path)
    path.write_text(json.dumps({"schema_version": "sarguardian-review-record/1.0",
                                "state": "DONE", "history": [{"state": "NEW"}]}),
                    encoding="utf-8")
    with pytest.raises(ValueError, match="unknown state"):
        load_review_record(path)
