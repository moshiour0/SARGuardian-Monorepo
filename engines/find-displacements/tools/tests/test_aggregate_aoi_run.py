from pathlib import Path

from tools.aggregate_aoi_run import (
    assess_maturity_consistency,
    candidate_list_order_label,
    matching_product_stats_rows,
)


def test_matching_catalog_and_reader_maturity_is_passable():
    state, warnings, conflict = assess_maturity_consistency("PROVISIONAL", "PROVISIONAL")
    assert state == "MATCH"
    assert warnings == []
    assert not conflict


def test_unmapped_local_crid_defers_to_asf_but_remains_visible_warning():
    state, warnings, conflict = assess_maturity_consistency("PROVISIONAL", "UNKNOWN")
    assert state == "CATALOG_CLASSIFIED_LOCAL_CRID_MAP_UNKNOWN"
    assert len(warnings) == 1
    assert "local CRID classifier reports UNKNOWN" in warnings[0]
    assert not conflict


def test_known_reader_catalog_maturity_disagreement_is_hard_conflict():
    state, warnings, conflict = assess_maturity_consistency("PROVISIONAL", "BETA")
    assert state == "CONFLICT"
    assert warnings == []
    assert conflict


def test_missing_reader_maturity_never_silently_counts_as_matched():
    state, warnings, conflict = assess_maturity_consistency("PROVISIONAL", "")
    assert state == "READER_MATURITY_NOT_REPORTED"
    assert warnings
    assert not conflict


def test_dashboard_chart_groups_metric_by_family_and_exact_column():
    source = (Path(__file__).resolve().parents[1] / "aggregate_aoi_run.py").read_text(encoding="utf-8")
    assert 'id="metricSeries"' in source
    assert "function seriesKey(p)" in source
    assert "vals=all.filter(function(p){return seriesKey(p)===key})" in source
    assert "Maturity (ASF / reader)" in source
    assert '"science_maturity","maturity_validation"' in source


def test_gunw_stats_row_matches_manifest_name_without_h5_suffix():
    rows = [{"file": "NISAR_L2_PR_GUNW_EXAMPLE.h5", "layer": ""}]

    assert matching_product_stats_rows(rows, "NISAR_L2_PR_GUNW_EXAMPLE", "GUNW") == rows


def test_goff_stats_match_granule_without_suffix_and_keep_only_layer2():
    rows = [
        {"file": "NISAR_L2_PR_GOFF_EXAMPLE.h5", "layer": "HH/layer1"},
        {"file": "NISAR_L2_PR_GOFF_EXAMPLE.h5", "layer": "HH/layer2"},
        {"file": "NISAR_L2_PR_GOFF_OTHER.h5", "layer": "HH/layer2"},
    ]

    assert matching_product_stats_rows(rows, "NISAR_L2_PR_GOFF_EXAMPLE", "GOFF") == [rows[1]]



def test_stage2_is_wired_after_the_screen_and_fail_closed():
    source = (Path(__file__).resolve().parents[1] / "aggregate_aoi_run.py").read_text(encoding="utf-8")
    assert "from stage2.stage2_flagged_velocity import run_stage2" in source
    assert "run_stage2(" in source
    assert '"stage2_flagged_velocity":stage2' in source
    assert '"STAGE2_FLAGGED_VELOCITY_FAILED"' in source
    assert "FIND_DISPLACEMENTS_STAGE2_STATUS=" in source
    # A Stage 2 failure is appended to errors, so the run becomes PARTIAL
    # and the Assemble gate exits 1: a green outer job is invalid if a
    # required inner stage failed.
    stage2_block = source[source.index("from stage2.stage2_flagged_velocity"):source.index("# Point-buffered common-reference processing")]
    assert 'errors.append({' in stage2_block
    assert '"problem": "STAGE2_FLAGGED_VELOCITY_FAILED"' in stage2_block
    # Zero flagged polygons is not a failure and measures nothing.
    assert '"status": "NOT_RUN_SCREEN_UNAVAILABLE"' in source
    stage2_source = (Path(__file__).resolve().parents[1].parent / "stage2" / "stage2_flagged_velocity.py").read_text(encoding="utf-8")
    assert '"NO_FLAGGED_POLYGONS"' in stage2_source
    assert "This is not a measurement of zero motion." in stage2_source


def test_find_displacements_screen_is_target_free_and_family_separated():
    source = (Path(__file__).resolve().parents[1] / "aggregate_aoi_run.py").read_text(encoding="utf-8")
    screen = (Path(__file__).resolve().parents[1] / "aoi_wide_displacement_screen.py").read_text(encoding="utf-8")
    assert "run_aoi_wide_screen(" in source
    assert '"aoi_wide_displacement_screen":aoi_wide_screen' in source
    assert '"target_required": False' in screen
    assert '"target_coordinates_used": False' in screen
    assert '"family": "GOFF_ONLY"' in screen
    assert "GUNW LOS time-series output is calculated separately; no cross-family fusion is performed." in screen
    assert "TARGET_LATITUDE" not in screen
    assert "TARGET_LONGITUDE" not in screen


def _screen_with_series(counts):
    return {
        "schema_version": "sarguardian-find-displacements-aoi-screen/1.0",
        "status": "COMPLETED_EXPLORATORY_RANKING",
        "series": [
            {"series_id": series_id, "candidate_components": count}
            for series_id, count in counts
        ],
    }


def test_candidate_list_order_labels_fd23_series_blocks() -> None:
    # FD-23 screen summary (run 47095445346): D048 BW2000 has 13 components,
    # A098 BW4000 has 33; the D048 BW4000 / X05026 / D149 series have 0.
    label = candidate_list_order_label(
        _screen_with_series(
            [
                ("GOFF_PR_P05023_D048_F074_BW2000_SH", 13),
                ("GOFF_PR_P05023_D048_F074_BW4000_SH", 0),
                ("GOFF_PR_P05023_A098_F016_BW4000_SH", 33),
                ("GOFF_PR_X05026_A098_F016_BW4000_SH", 0),
                ("GOFF_PR_P05023_D149_F074_BW2000_SH", 0),
                ("GOFF_PR_P05023_D149_F074_BW4000_SH", 0),
            ]
        )
    )
    assert label["rule"] == (
        "Stage 1 component-size order within each series block (largest first)"
    )
    assert label["series_blocks"] == [
        "GOFF_PR_P05023_D048_F074_BW2000_SH",
        "GOFF_PR_P05023_A098_F016_BW4000_SH",
    ]
    assert label["is_priority_order"] is False
    assert label["velocities_play_no_part_in_order"] is True
    assert label["note"] == (
        "Candidates are listed in Stage 1 component-size order within each "
        "series block (largest first; D048 block, then A098 block). This order "
        "is NOT a priority order. Velocities are shown per candidate but play "
        "no part in the order."
    )


def test_candidate_list_order_adds_d149_block_for_fd24_fd27() -> None:
    label = candidate_list_order_label(
        _screen_with_series(
            [
                ("GOFF_PR_P05023_D048_F074_BW2000_SH", 5),
                ("GOFF_PR_P05023_A098_F016_BW4000_SH", 2),
                ("GOFF_PR_P05023_D149_F074_BW2000_SH", 6),
            ]
        )
    )
    assert label["series_blocks"] == [
        "GOFF_PR_P05023_D048_F074_BW2000_SH",
        "GOFF_PR_P05023_A098_F016_BW4000_SH",
        "GOFF_PR_P05023_D149_F074_BW2000_SH",
    ]
    assert "D149 block" in label["note"]
    assert "D048 block, then A098 block, then D149 block" in label["note"]


def test_candidate_list_order_survives_a_failed_or_empty_screen() -> None:
    for screen in ({}, {"status": "SCREEN_FAILED"}, {"series": []}, None):
        label = candidate_list_order_label(screen)
        assert label["series_blocks"] == []
        assert label["is_priority_order"] is False
        assert label["note"] == (
            "Candidates are listed in Stage 1 component-size order within each "
            "series block (largest first). This order is NOT a priority order. "
            "Velocities are shown per candidate but play no part in the order."
        )


def test_run_summary_carries_candidate_list_order_and_html_states_it() -> None:
    source = (Path(__file__).resolve().parents[1] / "aggregate_aoi_run.py").read_text(
        encoding="utf-8"
    )
    assert '"candidate_list_order":candidate_list_order_label(aoi_wide_screen)' in source
    assert "def candidate_list_order_label(" in source
    # The run dashboard HTML states the same rule as a processing caveat.
    assert "Candidate list order: Stage 1 component-size order within each series block" in source
    assert "not a priority order; velocities play no part in the order." in source
    # The label is a label only: no ranking, score, sort control or Top-N
    # is introduced anywhere in the aggregate.
    assert "candidate_list_order_label" in source
    assert "priority_score" not in source
    assert "Top-5" not in source
