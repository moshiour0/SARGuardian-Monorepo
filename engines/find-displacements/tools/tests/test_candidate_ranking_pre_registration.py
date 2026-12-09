"""Candidate ranking pre-registration v1.0: frozen record matches the code.

The pre-registration (docs/policies/candidate-ranking-pre-registration-v1.0.json)
freezes the ordering key, tie-breaks and missing-data rules for the next
validation run. This test pins that record to the offline evaluation script
that implements the same spec (tools/analysis/offline_home_rate_ordering.py):
if either side drifts, the test fails instead of silently judging a future
run under a different rule than the one that was frozen.

The record is deliberately separate from Flagging Policy v2.0: v2.0 is
frozen and its change control forbids in-place edits, so the ranking
pre-registration lives in its own frozen file. The last test guards that
v2.0 was not edited in place to carry the ranking rules.
"""

from __future__ import annotations

import json
from pathlib import Path

from tools.analysis.offline_home_rate_ordering import (
    MISSING_DATA_RULE,
    ORDERING_KEY,
    TIE_BREAKS,
    UNRANKED_MARK,
)


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def _pre_registration() -> dict:
    return json.loads(
        (
            _repo_root()
            / "docs"
            / "policies"
            / "candidate-ranking-pre-registration-v1.0.json"
        ).read_text(encoding="utf-8")
    )


def test_pre_registration_is_frozen_v1() -> None:
    record = _pre_registration()
    assert record["name"] == "SARGuardian Candidate Ranking Pre-registration"
    assert record["version"] == "1.0"
    assert record["status"] == "FROZEN"
    assert record["frozen_date"] == "2026-12-10"
    assert record["flagging_policy_version"] == "2.0"
    assert record["stage2_contract_version"] == "1.1"
    assert record["science_revision_short"] == "006d4cd"
    assert "never edited in place" in record["change_control"]


def test_pre_registration_key_matches_offline_implementation() -> None:
    record = _pre_registration()
    ordering = record["ordering"]
    assert ordering["key"] == ORDERING_KEY
    assert ordering["tie_breaks_in_order"] == TIE_BREAKS
    assert ordering["key_definition"].startswith(
        "The Stage 2 pooled estimator exactly as implemented"
    )
    assert "No cross-track averaging" in ordering["key_definition"]
    assert "home series only" in ordering["key_definition"]


def test_pre_registration_missing_data_rules_match_offline_implementation() -> None:
    record = _pre_registration()
    rules = record["ordering"]["missing_data_rules"]
    assert UNRANKED_MARK in rules["no_usable_home_pair"]
    assert "never zero-filled" in rules["no_usable_home_pair"]
    assert "never silently dropped" in rules["no_usable_home_pair"]
    assert "in file order" in rules["no_usable_home_pair"]
    # The full rule sentence is the same rule the script emits.
    assert MISSING_DATA_RULE.startswith("Polygons with no usable home pair")
    assert "never zero-filled" in MISSING_DATA_RULE
    assert "never silently dropped" in MISSING_DATA_RULE
    assert "not imputed" in rules["withheld_cross_track"]
    assert "reported, not imputed" in rules["withheld_cross_track"]


def test_pre_registration_forbids_scores_and_requires_track_labelling() -> None:
    record = _pre_registration()
    prohibited = " ".join(record["ordering"]["prohibited"])
    assert "No arbitrary weights" in prohibited
    assert "No composite score" in prohibited
    assert "No risk probability" in prohibited
    assert "No hazard score" in prohibited
    assert "must not be fused into one number" in prohibited
    assert "per home series" in record["ordering"]["track_rule"]
    assert "track-independent ordering does not exist" in record["ordering"]["track_rule"]
    assert "NOT a validated ranking" in record["ordering"]["status_of_ordering"]
    displayed = record["ordering"]["displayed_alongside_each_position"]
    assert any("95% CI" in item for item in displayed)
    assert any("RGI ice fraction" in item for item in displayed)


def test_pre_registration_has_all_seven_bars_and_bar_1_is_frozen() -> None:
    record = _pre_registration()
    bars = record["validation_protocol_bars"]
    assert sorted(bars) == sorted(
        [
            "bar_1_pre_registration",
            "bar_2_independent_positives",
            "bar_3_retrieval",
            "bar_4_stability",
            "bar_5_track",
            "bar_6_negative_control",
            "bar_7_claim",
        ]
    )
    assert "FROZEN 2026-12-10" in bars["bar_1_pre_registration"]["status"]
    assert "NOT TESTABLE" in bars["bar_2_independent_positives"]["status"]
    assert "NOT TESTABLE" in bars["bar_3_retrieval"]["status"]
    assert "FAILS" in bars["bar_4_stability"]["status"]
    assert "track-conditional" in bars["bar_5_track"]["status"]
    assert "NOT TESTABLE" in bars["bar_6_negative_control"]["status"]
    assert bars["bar_7_claim"]["status"].startswith("FAIL")
    assert "No validated-prioritisation claim is permitted" in bars["bar_7_claim"]["status"]


def test_flagging_policy_v2_was_not_edited_in_place_for_ranking() -> None:
    policy = json.loads(
        (_repo_root() / "docs" / "policies" / "flagging-policy-v2.0.json").read_text(
            encoding="utf-8"
        )
    )
    assert policy["version"] == "2.0"
    assert policy["status"] == "FROZEN"
    assert "candidate_ranking_pre_registration" not in policy
    assert "candidate-ranking-pre-registration" not in json.dumps(policy)
    assert "ranking" not in policy.get("schema_version", "")
