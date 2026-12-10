# Flagging Calibration Report — Policy v2.0

| Field | Detail |
|---|---|
| Document | Flagging Calibration Report v2.0 |
| Date | 2026-12-03 |
| Policy | SARGuardian Flagging Policy v2.0 (frozen 2026-12-03), science revision `006d4cd` |
| Calibration status | **NOT_CALIBRATED** — the v1.0 calibration is measured and complete (C3 failed), and the v2.0 threshold set has now been run against the controls (FD-20–FD-22, 2026-12-03, zero components; §7). The formal re-computation with `calibrate_flagging.py` against the new summaries has now been run and recorded (2026-12-10, PR #37): C1–C7 PASS in-sample, recorded in the machine-readable companion (`flagging-calibration-report-v2.0.json`, provenance 2026-12-10), with the held-out false-positive record in `flagging-calibration-report-heldout-v2.0.json`. The verdict stays NOT_CALIBRATED because the calibration is in-sample — the 12-px floor was tuned on these same controls (one 11-px false positive under v1.0) — so this is not calibration in full. |
| Machine-readable form | `flagging-calibration-report-v2.0.json` (same directory) |
| Supersedes | `flagging-calibration-report-v1.0.md` for the threshold revision. The v1.0 report and policy stay frozen and untouched; this report is the record for v2.0. |
| Positive-control stats | `langtang-positive-control-stats-2026-12-01.json` (same directory; measured under v1.0) |
| Control runs | Runs #17, #18, #19 (2026-12-02), stored in Supabase `public.displacement_jobs` |
| Machinery | `engines/find-displacements/calibration/calibrate_flagging.py`, `engines/find-displacements/calibration/stable_ground_control.py` |

---

## 1. What this report is

Calibration is a single, pre-registered exercise (policy v2.0, §6). The v1.0 instalment of this report recorded the machinery, the positive-control side measured from real stored data, and the proposed control polygons — with the control run still pending. That run has now happened: three control runs (#17, #18, #19) completed on 2026-12-02, and the criteria were computed from their real screen summaries plus the positive control (run #16). The result is recorded in §2–§3: the calibration failed C3 under v1.0. The owner then approved a threshold revision (§4), which policy v2.0 issues. This report is the v2.0 record: the v1.0 outcome, the revision and its evidence, the C4 machinery fix (§5), the completed v2.0 control rerun (FD-20–FD-22; §7), and the formal recomputation now recorded (§2 and §7; PR #37).

---

## 2. Criterion status

| # | Criterion | Status | Evidence |
|---|---|---|---|
| C1 | Stable-ground control completed on the approved areas with the identical stack and pinned revision. | PASS under v1.0; re-run under v2.0 DONE (FD-20–FD-22, 2026-12-03, §7) | Control runs #17 (LANGTANG-CONTROL-01) and #18 (LANGTANG-CONTROL-02) completed on the approved polygons with the identical stack and pinned revision (main `9c908209`, science `006d4cd`); repeat run #19 completed. Mask tifs exist per control. The v2.0 re-run (FD-20 control-01, FD-21 control-02, FD-22 control-01 repeat) repeated this under the new threshold set (workflow head `38d35e56`, science `006d4cd`); screen summaries retained locally with candidate_count 0 on all three runs. |
| C2 | False-positive rate measured on stable ground, as flagged pixels and components per unit area, denominator stated. | PASS under v1.0; re-measured under v2.0 (FD-20–FD-22, §7) | Control-01: 1 component / 3.033 km² = 0.33/km² (11 persistent px, 0.0704 km² flagged). Control-02: 0 / 2.543 km² = 0. Pooled: 1 / 5.576 km² = 0.18/km². By the code's valid-area definition (series-summed valid pixels × 6,400 m²): control-01 0.158/km², control-02 0, pooled 0.066/km². Caveat: only 10/16 products (control-01) and 12/16 (control-02) carry screen data; the rate is measured on the available data. Under v2.0 (FD-20–FD-22): 0 components on both controls, pooled 0/km² on 5.576 km² (95% upper bound about 0.54/km²). |
| C3 | Owner-approved target for that rate is met, or the threshold set is revised and C1–C2 are repeated. | FAIL under v1.0; target MET under v2.0 (FD-20–FD-22, §7) | Target (owner-approved 2026-12-02, before the runs): zero flagged components per control polygon. Control-01 flagged 1 component (`GOFF_PR_P05023_A098_F016_BW4000_SH-C001`, 11 px, centroid 85.548064, 28.263176, pairs_with_candidate 2 of 4, mean cross-pair directional coherence 0.9868); control-02 flagged 0. The target is per polygon, so the calibration as a whole fails C3. The same zero target applies to the v2.0 re-run. Under v2.0 the re-run met it: 0 components on control-01 (FD-20) and 0 on control-02 (FD-21). |
| C4 | Positive control retained: the calibrated threshold set still flags the Langtang moving area. | PASS under v1.0 (mapped); retention confirmed under v2.0 | Run #16 flags 60 components (top-level status `COMPLETED_EXPLORATORY_RANKING`; 3 series `EXPLORATORY_RANKING_ONLY`). The code's C4 check required the per-series status and could never pass on real output; the fix is in §5 and the evaluation applied the mapping by hand, recorded in the work log. Computed from run #16 data under v2.0: 46 of 60 candidates survive the 12-px floor, so retention still holds. Confirmed by the fresh v2.0 Langtang run FD-23 (id 47095445346, main `36297b97`): 46 flagged, 46/46 measured under the fixed Stage-2 geometry. |
| C5 | Dynamic floors reported, not hidden. | PASS | Reader floors recorded in the control AND positive-control runs: positive #16, 12 GOFF pairs, median 20.115 mm/day (range 8.09–106.45); control-01, 6 GOFF pairs, median 33.045 (16.81–54.07); control-02, 8 GOFF pairs, median 12.205 (5.09–100.68). Repeat identical to control-01. GUNW carries no detect floor in any run. This resolves the v1.0 policy/report discrepancy (policy PARTIAL vs report PASS) under every reading. |
| C6 | Reproducibility: a second run returns the same mask and status. | PASS under v1.0 (measured manually); v2.0 repeat comparison DONE (FD-22 vs FD-20, §7) | Repeat run #19 reproduced control-01 run #17 exactly at mask level: all four `persistent_candidate_mask.tif` byte-identical (A098 BW4000 `f4d4a86f…`, D048 BW2000 `0e91b169…`, D048 BW4000 `6e19d8bd…`, X05026 `b73ee5ba…`); `candidates.geojson` SHA `7b18c65e…` and `candidates.csv` SHA `3e338c6f…` identical; screen status and candidate count identical (1, same C001). The 5-byte derived-bundle difference is run ids and timestamps embedded in JSON; no science content differs. C6 is now evaluated in code from operator-supplied SHA evidence (PR #37): PASS with valid SHA evidence, FAIL on malformed or mismatched evidence, NOT_RUN without it. The mask comparison itself is still done by the operator — the code validates the supplied digests, it does not compute the comparison. Under v2.0, repeat run FD-22 reproduced control-01 run FD-20 exactly at mask level (all four masks byte-identical, same four SHA-256 prefixes as the v1.0 repeat; `aoi-displacement-candidates.geojson` and `.csv` identical; candidate_count 0 on both runs). |
| C7 | No unexplained code–policy difference. | PASS | Policy v2.0 matches a fresh read of `run_aoi_wide_screen` and `build_aoi_spatial_candidate_report` on `006d4cd`, enforced by `test_flagging_policy_matches_code` (now pinning v2.0, with a guard that v1.0 stays frozen at 10 px). The two known wording inconsistencies are recorded: the C4 status string (fixed, §5) and 4-connectivity in code vs "8-connected clusters" wording in the `stable_ground_control.py` docstring and geojson method (polygons unaffected). |

**Verdict: NOT_CALIBRATED.** C3 failed under v1.0, so the policy stays uncalibrated and the thresholds stay labelled uncalibrated. The v2.0 re-run specified in §6 has now happened (FD-20–FD-22, 2026-12-03; zero components on both controls — see §7), and the formal re-computation with `calibrate_flagging.py` against the new summaries has now been run and recorded (2026-12-10, PR #37; C1–C7 PASS in-sample, recorded in the JSON companion). The verdict stays NOT_CALIBRATED because the calibration is in-sample: the control set was used for tuning, so the zero-flag result is an in-sample false-positive check, not an out-of-sample validation and not calibration in full.

---

## 3. The v1.0 calibration, measured

**Control runs (2026-12-02, all on main `9c908209`, science `006d4cd`, dates 2026-06-20 to 2026-08-23, `full-aoi-baseline`, `derived-only`):**

| Run | Control | GitHub run | Row | Result | Flagged |
|---|---|---|---|---|---|
| #17 | LANGTANG-CONTROL-01 (3.033 km²) | 46746359847 | `22f79fe8-33a5-4496-b8ea-c951343e6ed8` | Succeeded, 5 min 37 s, 16/16 products | 1 component (11 px, A098 BW4000 C001) |
| #18 | LANGTANG-CONTROL-02 (2.543 km²) | 46748436734 | `6492ff4c-8c11-472d-aaa3-7b2a08f8315f` | Succeeded, 19 min 44 s, 16/16 products | 0 |
| #19 | LANGTANG-CONTROL-01 (repeat) | 46752847162 | `e406d7a2-77b9-4372-b4ee-18e8c9f3fd11` | Succeeded, 10 min 13 s, 16/16 products | 1 (same C001, masks byte-identical to #17) |

**Positive control.** Run #16 (46733755242, row `63a99fe5…`), succeeded, 24/24 products, 60 flagged polygons, 45 measured. Its screen summary and mask files are the positive-control inputs; the computation used `calibrate_flagging.py` from the real screen summaries with target 0 and pixel area 6,400 m² (80 m × 80 m mask pixels). Raw CLI outputs are saved at `~/workspace/sarguardian-work/calibration-eval-2026-12-02/`.

**The single false positive.** The control-01 component sits inside control-01 near its eastern edge, about 1.9 km south of the detachment point (85.5496, 28.2801), on ground asserted stable by construction (≥1,128 m from the nearest scar edge). It is a real measurement on asserted-stable ground, not a run error.

**Median convention (resolved).** The v1.0 report §4 medians 35.00/21.02 are median-high values; standard medians are 33.51/19.81. The calibration code's `_median` is the standard median, and the report JSON's C5 median 20.115 is standard. §4 is descriptive, not a criterion input, so no criterion changes.

---

## 4. The threshold revision (owner decision 2026-12-03)

**Decision.** The owner raised `minimum_component_pixels` (AOI-wide screen) from 10 to 12 and authorised re-running the three controls. This is the change policy v2.0 issues.

**Why this knob.** The 11-px false positive sits barely above the 10-px floor, so raising the floor to 12 removes it. It is the only knob fully quantified from the tables and the minimal change that meets the target. Rejected alternatives, with the evidence: persistence 2 → 3 would remove all 60 positive-control candidates (all have exactly 2 pairs); coherence 0.75 → 0.99 would remove 53 of 60 (the false positive's coherence is 0.9868; only 7 of 60 are ≥0.9868); no robust-z cutoff separates the component (its score sits inside the positive distribution, 39 of 239 repeated features below 13.15); the offset floor (0.25 m) is not quantified (the false positive's offset magnitudes are not in the candidate tables).

**Consequence for the positive control.** Computed from run #16's `stage2-result.json`: 14 of the 60 flagged candidates drop (5 at 10 px + 9 at 11 px); 46 remain, so C4 still passes. The 14 include the 11-px D149-track candidate (`GOFF_PR_P05023_D149_F074_BW2000_SH-C001`, pooled 158.25 mm/day, 95% CI [148.31, 168.20]), the only candidate on the Langtang track, and the 11-px C015 artifact (9,256.60 mm/day, not credible ground motion; removing that one is good). The D149 loss is a real scientific cost, accepted by the owner's decision. Five of the fourteen are above 100 mm/day.

**Caveat.** This revision is tuned on n=1: one false positive. The justification is a noise-floor argument (11 px barely above the 10-px floor), not a measured separation between false positives and real movement. The v2.0 re-run measures whether the new floor actually holds on stable ground.

**Alternative considered and not taken.** Accept C3 FAIL, keep policy v1.0 uncalibrated, and report the measured false-positive rate (0.18/km² pooled). That is a legitimate outcome under §6 — but the calibration's stated path after a C3 fail is revision + repeat, which is what the owner chose.

---

## 5. The C4 machinery fix

`calibrate_flagging.py`'s C4 check required the positive run status to equal `EXPLORATORY_RANKING_ONLY`, which is the per-series status. Real screen output carries the top-level status `COMPLETED_EXPLORATORY_RANKING` (screen code lines 709–711; verified in run #16's `screen-summary.json`), so with real screen output C4 could never be PASS from the code — the v1.0 evaluation returned C4 PARTIAL for a positive control with 60 components. The fix (in this version, separate commit): accept the top-level status `COMPLETED_EXPLORATORY_RANKING` when at least one series is `EXPLORATORY_RANKING_ONLY`, keeping the legacy `EXPLORATORY_RANKING_ONLY` top-level status accepted for synthetic summaries. A top-level `COMPLETED_EXPLORATORY_RANKING` with no exploratory series is still not retention. Covered by tests with a real-shaped screen summary. C6 is now evaluated in code from operator-supplied SHA evidence (PR #37): PASS with valid SHA evidence, FAIL on malformed or mismatched evidence, NOT_RUN without it — the code no longer hardcodes `NOT_RUN`. The mask comparison itself is still done by the operator and recorded as evidence.

---

## 6. What the v2.0 re-run must supply

**Update 2026-12-06 (round 19): the runs specified here have now happened — see §7 for the run table and outcomes.** **Update 2026-12-10 (PR #37): the formal re-computation with `calibrate_flagging.py` against the FD-20–FD-22 summaries has now been run and its output recorded (C1–C7 PASS in-sample; machine-readable companion, provenance 2026-12-10; held-out false-positive record in `flagging-calibration-report-heldout-v2.0.json`).** The verdict stays NOT_CALIBRATED. The in-sample caveat also still applies: the control set was used for tuning, so the zero-flag result is an in-sample false-positive check, not an out-of-sample validation.

A full calibration under the v2.0 threshold set needs three new workflow runs. This change cannot dispatch them; the parent merges this PR and dispatches afterwards. The re-run must supply, for each approved control polygon:

1. **Control runs.** One Find Displacements Stage 1 job per approved control polygon (LANGTANG-CONTROL-01, LANGTANG-CONTROL-02), same dates (2026-06-20 to 2026-08-23), same product types, same pinned science revision (`006d4cd`), policy v2.0 parameters. New job ids and idempotency keys; the same request fingerprints (thresholds are not a fingerprint input). Retain `screen-summary.json` and `persistent_candidate_mask.tif` per control, with run status, and store the control job records in Supabase labelled as controls.
2. **Positive-control re-check.** No new positive-control run is needed for the computation: run #16's data, re-screened under v2.0, keeps 46 of 60 candidates, so C4 still passes. The re-run comparison must confirm retention against the new control results.
3. **Reproducibility pair (C6).** A second run of one control (the repeat of control-01, as in v1.0) on the same inputs, code revision and parameters, with a mask comparison (identical mask SHA-256), done by the operator and recorded.
4. **Pixel area (m²)** of the mask raster grid (6,400 m², 80 m × 80 m), so flagged density can be reported per km² as well as per valid pixel; re-verify from each control run's own mask tif.
5. **Owner-approved C3 target** (criterion C3) — already recorded before the v1.0 runs and unchanged for v2.0: zero flagged components per control polygon.
6. **Threshold sensitivity.** If any threshold set is varied, the control and the positive control are re-run together at each set, and the sensitivity analysis in `calibrate_flagging.py` is run over the resulting summaries. A threshold set that passes only one side is not calibrated.

When those arrive, the calibration is re-run with `calibrate_flagging.py`, the criteria table in §2 is updated from its output, and a calibrated policy version is issued if and only if every criterion passes. If any criterion fails, the policy stays at v2.0, the failure is recorded here, and the thresholds remain labelled uncalibrated.

---

## 7. The v2.0 control re-run (FD-20–FD-22, 2026-12-03)

The three control runs specified in §6 were dispatched on 2026-12-03 under policy v2.0 (workflow head `38d35e56`, science `006d4cd1485cf80e509eaf8717c12e9c6390ac09`, dates 2026-06-20 to 2026-08-23, `full-aoi-baseline`, `derived-only`). All three completed with workflow success, 16/16 products each.

| Run | Control | GitHub run | Supabase row | Result | Flagged |
|---|---|---|---|---|---|
| FD-20 (#20) | LANGTANG-CONTROL-01 (3.033 km²) | 47043789754 | `53da5a07-843d-425f-b376-685f1711b660` | Succeeded, 18 min 02 s | 0 components (`screen-summary.json` candidate_count 0) |
| FD-21 (#21) | LANGTANG-CONTROL-02 (2.543 km²) | 47046389559 | `2a58ef7e-b56c-49be-9e49-8e0274e940d7` | Succeeded, 5 min 05 s | 0 components (`screen-summary.json` candidate_count 0) |
| FD-22 (#22) | LANGTANG-CONTROL-01 (repeat) | 47047299369 | `514e2b6d-71c7-47fc-b464-e1c0c38040e0` | Succeeded, 5 min 31 s | 0 components (`screen-summary.json` candidate_count 0) |

**Pooled result.** 0 components on 5.576 km² of controls, pooled false-positive rate 0/km² (95% upper bound about 0.54/km²). The C3 zero target is met under v2.0 on both polygons.

**Dashboard artifacts (downloaded via the browser; local SHA-256 matches the GitHub digest exactly).** FD-20 `sarguardian-aoi-dashboard-47043789754-1.zip`, SHA-256 `6a17ea043b10226c1df0edd80be1883323f614e835bb71ab87f37ee681244190`; FD-21 `sarguardian-aoi-dashboard-47046389559-1.zip`, SHA-256 `5b7bb7ae8e959e13e3d3a91495592c9a5c4defaf34a7a0639d1a2af8d02a44b5`; FD-22 `sarguardian-aoi-dashboard-47047299369-1.zip`, SHA-256 `bc2cfffc92c881011bb3693225743407118161949df718d0bb99360e06401335`.

**C6 repeat comparison (FD-22 vs FD-20), done locally 2026-12-06.** All four `persistent_candidate_mask.tif` byte-identical (A098 BW4000 `f4d4a86f0b32…`, D048 BW2000 `0e91b169cf5a…`, D048 BW4000 `6e19d8bdece1…`, X05026 `b73ee5ba95b3…`); `aoi-displacement-candidates.geojson` SHA-256 `1502d3af05ad0575…` and `.csv` SHA-256 `f0e31973878e83b8…` identical on both runs. The repeat reproduced control-01 exactly at mask level.

**What still blocks a CALIBRATED verdict.** (i) The formal re-computation with `calibrate_flagging.py` against the FD-20–FD-22 summaries has now been run and recorded (2026-12-10, PR #37; C1–C7 PASS in-sample, recorded in the JSON companion; the held-out false-positive record is in `flagging-calibration-report-heldout-v2.0.json`), so (i) no longer blocks. (ii) The control set was used for tuning, so the zero-flag result is an in-sample false-positive check, not an out-of-sample validation and not a calibration. The verdict stays NOT_CALIBRATED because of (ii).
