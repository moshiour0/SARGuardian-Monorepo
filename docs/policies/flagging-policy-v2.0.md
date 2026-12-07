# SARGuardian Flagging Policy

## Version 2.0 — FROZEN

| Field | Detail |
|---|---|
| Document | SARGuardian Flagging Policy v2.0 (Frozen) |
| Frozen | 2026-12-03, by owner decision (see §1, "What changed in v2.0"); owner countersignature block in §9 |
| Status | **FROZEN — UNCALIBRATED_EXPLORATORY.** Frozen means versioned and change-controlled. It does not mean calibrated. |
| Science revision | `006d4cd1485cf80e509eaf8717c12e9c6390ac09` (the single promoted revision; PR #15 merged 2026-12-01) |
| Applies to | Find Displacements — AOI-wide displacement screen |
| Code reference | `engines/find-displacements/tools/aoi_wide_displacement_screen.py` — `run_aoi_wide_screen` |
| Second screen | `engines/find-displacements/dashboard/aoi_displacement_candidates.py` — `build_aoi_spatial_candidate_report` |
| Machine-readable form | `flagging-policy-v2.0.json` (same directory) |
| Supersedes | Flagging Policy v1.0 (Frozen), 2026-12-01 |
| Calibration report | `flagging-calibration-report-v2.0.md` (same directory) |
| Stage 2 contract | `stage2-flagged-velocity-contract-v1.0.md` (same directory) |

**How to read the evidence labels.** *Verified (from code)* = stated in the code reference above, read fresh at freeze time on main `cc251dc1`. *Audit (23 Nov 2026)* = found in the full code-by-code audit of `moshiour0/SARGuardian-Monorepo` at commit `c1ef8549`. *Measured* = taken from a stored result or a live query named in the text. *Open* = not yet decided, not yet measured, or proposed for owner approval. No claim in this document should be read as stronger than its label.

---

## 1. Purpose and status

The purpose of this policy is to define, in one citable place, what SARGuardian means by "flagged" when the AOI-wide displacement screen marks part of an area of interest (AOI) as a persistent candidate for closer analysis. In the project design, flagging is the gate between the first stage — find displacements across the whole AOI — and the second stage — analyse movement and velocity only inside the flagged area. A flagging rule that is not written down, versioned and tested cannot support that gate, and cannot be defended in a research paper.

**Verified (from code)** — The thresholds in §2 are the values implemented in `run_aoi_wide_screen` and `build_aoi_spatial_candidate_report` at science revision `006d4cd`. This document records them as they exist. It does not retrospectively present them as the product of calibration.

**Audit (23 Nov 2026)** — The full code audit found that the flagging thresholds were uncalibrated, with no stable-ground control, and that a distinct flagged-only velocity stage did not yet exist as a separate stage — velocity was computed AOI-wide. Those findings are the reason this policy exists.

**What freezing means here.** Freezing v1.0 records the rule exactly as implemented, with its uncalibrated status stated on the face of the document. A frozen uncalibrated policy is honest and testable; an unfrozen one is neither. Calibration issues a new version; it does not edit this one. Until a calibrated version exists, any output produced under these thresholds must be described as exploratory. That restriction is already reflected in the code's own run status, `EXPLORATORY_RANKING_ONLY` (§3).

---

### What changed in v2.0 (and why)

**Owner decision, 2026-12-03:** raise `minimum_component_pixels` (AOI-wide screen) from 10 to 12, and re-run the three calibration controls. That is the only threshold change in this version; every other value is identical to v1.0.

**Evidence.** Calibration under v1.0 (control runs #17, #18, #19; 2026-12-02): control-01 flagged one persistent component, `GOFF_PR_P05023_A098_F016_BW4000_SH-C001`, 11 px, 0.0704 km², centroid 85.548064, 28.263176, pairs_with_candidate 2 of 4, mean cross-pair directional coherence 0.9868; control-02 flagged 0. Pooled false-positive rate 0.18/km² (1 component across 5.576 km²). The C3 target — zero flagged components per control polygon, owner-approved before the runs — was NOT met, so the calibration as a whole failed C3 and the policy stayed `UNCALIBRATED_EXPLORATORY`.

**Why this knob.** The 11-px false positive sits barely above the 10-px floor, so raising the floor to 12 removes it. It is the only knob fully quantified from the tables and the minimal change that meets the target. Persistence 2 → 3 would remove all 60 positive-control candidates; coherence 0.75 → 0.99 would remove 53 of 60; no robust-z cutoff separates the component (its score sits inside the positive distribution).

**Consequence for the positive control.** Computed from run #16's `stage2-result.json`: 14 of the 60 flagged candidates drop (5 at 10 px + 9 at 11 px); 46 remain, so C4 still passes. The 14 include the 11-px D149-track candidate (`GOFF_PR_P05023_D149_F074_BW2000_SH-C001`, pooled 158.25 mm/day, 95% CI [148.31, 168.20]), the only candidate on the Langtang track, and the 11-px C015 artifact (9,256.60 mm/day, not credible ground motion; removing that one is good). The D149 loss is a real scientific cost, accepted by the owner's decision.

**Caveat.** This revision is tuned on n=1: one false positive. The justification is a noise-floor argument (11 px barely above the 10-px floor), not a measured separation between false positives and real movement. The v2.0 re-run measures whether the new floor actually holds on stable ground. Until the re-run passes C1–C7, v2.0 stays `UNCALIBRATED_EXPLORATORY`.

**Re-run plan.** Three sequential Find Displacements Stage 1 jobs through the SARGuardian AOI WKT dispatcher, same AOIs (LANGTANG-CONTROL-01, LANGTANG-CONTROL-02), same dates (2026-06-20 to 2026-08-23), same run profile (`full-aoi-baseline`), same retention (`derived-only`), new job ids and idempotency keys, same request fingerprints (thresholds are not a fingerprint input). C3 target stays zero flagged components per control polygon.

---

## 2. The thresholds as implemented today

### 2.1 AOI-wide displacement screen (`run_aoi_wide_screen`, GOFF only)

| Parameter (as in code) | Value | What it controls |
|---|---|---|
| `minimum_pairs` | 2 | Minimum number of displacement pairs supporting a candidate pixel. |
| `minimum_component_pixels` | 12 | Minimum size, in pixels, for a connected candidate component. |
| `local_window_px` | 41 | Local window, in pixels, for the local anomaly comparison. |
| `direction_window_px` | 5 | Window, in pixels, for directional estimation. |
| `minimum_offset_anomaly_m` | 0.25 | Minimum offset anomaly, in metres. Per pair, the enforced floor is `max(0.25 m, reader detect_floor_mm_day × elapsed pair days / 1000)`. |
| `minimum_robust_z` | 4.0 | Minimum robust z-score for the anomaly, against the global component-wise robust MAD scale (floored at 0.03 m). |
| `minimum_directional_coherence` | 0.75 | Minimum directional coherence within a pair (resultant coherence, 0–1). |
| `minimum_cross_pair_directional_coherence` | 0.75 | Minimum directional coherence across pairs (resultant coherence, 0–1). |

**Verified (from code)** — All eight values above, the file path `engines/find-displacements/tools/aoi_wide_displacement_screen.py`, and the function name `run_aoi_wide_screen`, read fresh at freeze time. A candidate must satisfy the screen as implemented in that function — this table is a record of its parameters, not a re-specification of its logic. If the code and this table ever differ, the code is what ran, the difference is a policy defect, and it must be resolved before any result under the newer code is described under v1.0. The test `test_flagging_policy_matches_code` enforces this equality on every run.

### 2.2 Spatial candidate screen (`build_aoi_spatial_candidate_report`)

A second, independent screen produces corroborating candidates from retained metric rasters (GOFF and GUNW). Its implemented defaults are:

| Parameter (as in code) | Value | What it controls |
|---|---|---|
| `threshold_robust_z` | 4.5 | Minimum robust z-score against the local (11 px) background window. |
| `minimum_repeat_pairs` | 2 | Minimum number of pairs supporting the same pixels for a `REPEATED_SPATIAL_CANDIDATE`. |
| `minimum_component_pixels` | 4 | Minimum size, in pixels, for a candidate component in this screen. |
| `minimum_valid_pixels` | 200 | Minimum valid pixels for a product raster to be examined. |
| `background_window_pixels` | 11 | Background window, in pixels, for the local noise estimate. |

A component that passes in only one pair is a `SINGLE_PAIR_CANDIDATE_UNCONFIRMED`, not a policy-grade flag. The AOI-wide screen (§2.1) is the primary flag; this screen corroborates it. Stage 2 consumes the §2.1 flagged polygons.

### 2.3 The rule as one rule

The pieces above are one rule, stated end to end. A pixel becomes a per-pair candidate when **all** of the following hold:

1. **Quality.** The pixel is inside the AOI, finite in range and azimuth, with correlation at or above the product's `correlation_min` (0.3 as tagged), and with enough local support (`local_count ≥ max(10, 20% of the 41×41 window)`).
2. **Anomaly.** Its local-detrended offset magnitude is at least the per-pair floor (§2.1, `minimum_offset_anomaly_m`), and its robust z-score against the global component-wise MAD scale is at least 4.0.
3. **Direction.** Within the pair, the local directional coherence over the 5×5 window is at least 0.75, with at least `max(5, 35% of the window)` direction samples.
4. **Persistence.** The pixel is a per-pair candidate in at least 2 pairs of the same series (same processing, track, direction, frame, bandwidth, polarisation and CRID; one acquisition interval counts once — duplicate intervals are deduped by validated pixel support), **and** its cross-pair directional coherence is at least 0.75.
5. **Clustering.** Persistent pixels are grouped into 8-connected components; only components of at least 12 pixels become candidate features, with IDs, centroids, areas and per-component persistence statistics.

The local floor rule: per pair, the offset threshold is `max(configured absolute floor, reader detect_floor_mm_day × elapsed pair days ÷ 1000)`. A missing reader floor falls back to the configured absolute floor and is reported per pair. The background scale is the global component-wise robust MAD after local detrending, floored at 0.03 m — an exploratory noise proxy, not a validated per-pixel detection floor.

---

## 3. What "flagged" means

"Flagged" has a narrow, operational meaning. It does not mean "confirmed moving", "unstable", or "about to fail". It means that a connected component has passed the AOI-wide screen in §2 persistently enough, across the available pairs, to be written into the candidate mask for ranking and follow-up.

| Term in code / output | Meaning in v1.0 |
|---|---|
| `persistent_candidate_mask.tif` | The mask output that records the flagged (persistent candidate) pixels for a run. It is the artefact a downstream stage or a reviewer must inspect — not a summary statistic alone. |
| `candidates.geojson` / `candidates.csv` | The flagged components (polygons) with IDs, centroids, areas and persistence statistics. Stage 2 consumes these polygons. |
| `EXPLORATORY_RANKING_ONLY` | Run status indicating the result is an exploratory ranking only. It must not be reported as a validated detection or as a flagged-only velocity result. |
| `INSUFFICIENT_TEMPORAL_SUPPORT` | Run status indicating there is not enough temporal support (pairs over time) to treat a candidate as persistent. Such a run produces no policy-grade flag. |
| `SCREEN_FAILED` | The screen failed; this must not be interpreted as no displacement. |

For reporting, editors and reviewers should require three things together: the mask file, the run status, and the parameter set in §2. A map image without the mask and status is not a flagging result under this policy.

---

## 4. What is uncalibrated — read this before using any threshold

This section is the most important limitation in this document. It prevents the most likely misreading: treating code defaults that happen to be in production as if they were scientifically calibrated values.

- The §2 thresholds are code defaults, not calibrated values. No calibration experiment that sets them is recorded anywhere in the project.
**Section 4 as it stands under v2.0.** The control design is implemented, the control polygons were approved, and the control run under v1.0 is complete (runs #17, #18, #19; 2026-12-02) — and the v2.0 re-run has now also completed (FD-20–FD-22, 2026-12-03, runs 47043789754, 47046389559, 47047299369; zero components on both controls, pooled 0/km² on 5.576 km²). The §2 thresholds remain code defaults, not calibrated values, until the formal re-computation with `calibrate_flagging.py` is run and recorded and the calibration report verdict changes from NOT_CALIBRATED.

- There is a completed stable-ground control under v1.0 (runs #17, #18, #19), and a measured false-positive rate under v1.0: 0.18/km² pooled (control-01 1 component / 3.033 km², control-02 0 / 2.543 km²). The v1.0 rate does not transfer to v2.0: the 12-px floor has now been run against stable ground (FD-20–FD-22, 2026-12-03), giving zero components on both controls, pooled 0/km² on 5.576 km². That is an in-sample check — the control set was used for tuning — not an out-of-sample validation, and the formal verdict stays NOT_CALIBRATED until the `calibrate_flagging.py` re-computation is run and recorded.
- The v1.0 C3 target (zero flagged components per control polygon) was NOT met under v1.0 — that failure is the reason v2.0 exists.
- Displacement floors are not fixed constants in this policy. In the engines code they are computed dynamically as 3σ-MAD / span rather than stored as fixed policy numbers. A floor therefore depends on the data in the run and cannot be quoted without the run that produced it.

**Figures that must not be presented as policy constants.** The figures 0.33 mm/day (described elsewhere as a Sentinel-1 precursor rate), 9.2 mm/day (NISAR floor for a 1 km window) and 32.0 mm/day (NISAR single-pixel floor) do not appear as constants in the engines code. They belong to the study-event context and to provisional project discussion, not to the implemented screen. They must not be copied into this policy, into code comments as thresholds, or into the paper as if the screen enforced them. If a future calibration justifies a floor in mm/day, it will enter the policy only as a new version, with its derivation and evidence attached.

**Audit (23 Nov 2026)** — "Flagging thresholds uncalibrated with no stable-ground control" was an explicit audit finding. §5 and §6 are the direct response to that finding.

---

## 5. Stable-ground control design

A stable-ground control answers the question the current thresholds cannot: when the ground is not moving, how often does this screen still flag it?

### What a control area must be

- **Independently stable:** stability must rest on evidence outside this screen — terrain and land cover with no known landslide, glacier, mining, construction or seasonal movement process in the study period — not on the screen itself returning no flag. Using the screen to choose its own control would be circular.
- **Comparable:** similar slope, aspect, land cover, snow and vegetation conditions, sensor geometry and data availability to the study AOI, so that noise, coherence and offset behaviour are comparable. A control that is artificially easier than the AOI will understate false positives.
- **Separate:** geographically separate from the moving area, large enough to contain many independent components at the `minimum_component_pixels` scale, and documented with a polygon, a rationale and a date range before it is processed.
- **Plural where possible:** more than one control area is preferred, so a single unusual site cannot set the policy.

### How it is measured — the same stack, without exception

Each control area is processed with the identical stack used for the study AOI: the same sensor data type, the same pair selection rules, the same `run_aoi_wide_screen` code on the pinned science revision, and the §2 parameters — unless the calibration step in §6 is explicitly testing a candidate change, in which case both the control and the positive control are re-run together. No smoothing, masking or manual clean-up may be applied to the control that is not also applied, by rule, to the study AOI. The outputs retained are the same as for any run: `persistent_candidate_mask.tif`, the run status, the full parameter set, and the dynamic floor values actually computed for that run.

### Implementation status at v2.0

The design is implemented as code in `engines/find-displacements/calibration/stable_ground_control.py` (proposal from stored terrain data, validation of a control polygon against the criteria above) and `engines/find-displacements/calibration/calibrate_flagging.py` (measurement and reporting from screen summaries). Control polygons for the Langtang AOI, computed from the stored sensitivity grid with scar and river-corridor exclusions, are published in `langtang-stable-ground-control-proposed.geojson` with the calibration report. They are **approved** (owner decision 2026-12-02, decision D3, §8) and were run under v1.0 as control-01 (#17), control-02 (#18) and repeat (#19). The same polygons are the controls for the v2.0 re-run.

---

## 6. Calibration plan and acceptance criteria

Calibration is a single, pre-registered exercise, not a series of informal trials. Before it starts, the owner approves in writing: the control areas, the positive control, the pinned science revision, the candidate parameter sets to be tested, and the acceptance criteria below. Results are then reported against those criteria as written, whether they pass or fail.

### Positive control: the Langtang job

**Measured** — Langtang, Gosaikunda-04 displacement job, 20 June – 23 August 2026, succeeded, in Supabase (`3cb81f99-f23c-434f-973d-3706a56ff776`), 12 GOFF + 11 GUNW products, processed under science revision `006d4cd`. Its stored per-product GOFF reader floors range 8.09–106.45 mm/day (median ≈ 20.1 mm/day). The job's own per-product range medians range from −179.9 mm to +309.42 mm — AOI-wide medians dominated by common-mode effects, which is why a flagged-only stage with a restricted mask is needed rather than an AOI-wide median.

The figure 44.49 mm median / 3.708 mm/day from the earlier record does **not** appear in the job's stored per-product statistics (GOFF-001, the closest product, records a 37.15 mm median and 3.096 mm/day). Its rate definition is Open — 44.49 mm over the 64-day window is ≈ 0.70 mm/day, so 3.708 mm/day must come from a different pair interval or estimator. Until its definition is established, it is used here only as AOI-wide context and must never be quoted as a flagged-only velocity.

Used correctly, the positive control checks sensitivity in the plain sense: a threshold set that stops flagging the Langtang moving area has gone too far, whatever it does on stable ground. Used incorrectly — as a single success story without a stable-ground rate — it proves nothing about false positives. This plan requires both sides.

### Acceptance criteria for a freeze of a calibrated version

| # | Criterion | Evidence required | Status entering v2.0 |
|---|---|---|---|
| C1 | Stable-ground control completed on the approved areas with the identical stack and pinned revision. | Control polygons and rationale; run logs; `persistent_candidate_mask.tif` for each control; run statuses. | PASS under v1.0 (runs #17, #18, #19); re-run under v2.0 COMPLETED 2026-12-03 (FD-20–FD-22; zero components on both controls; repeat matched at mask level) |
| C2 | False-positive rate measured on stable ground and reported as flagged pixels and flagged components per unit area, with the denominator stated. | A single reported rate per control and pooled, with the method stated. | PASS under v1.0 (pooled 0.18/km²); re-measured under v2.0 (FD-20–FD-22, 2026-12-03): pooled 0/km² on 5.576 km² (in-sample check) |
| C3 | Owner-approved target for that rate is met, or the threshold set is revised and C1–C2 are repeated. | Owner target recorded before calibration (Decision D2); pass/fail stated against it. | FAIL under v1.0 (control-01 flagged 1); same zero target for the v2.0 re-run, MET there (FD-20–FD-22: zero components on both controls) |
| C4 | Positive control retained: the calibrated threshold set still flags the Langtang moving area in the 20 Jun – 23 Aug 2026 job configuration. | Re-run mask and comparison to the original job. | PASS under v1.0 (mapped; run #16 flags 60). Computed under v2.0 from run #16 data: 46 of 60 survive, so retention still holds; the control re-run (FD-20–FD-22, 2026-12-03) is recorded in the calibration report §7 |
| C5 | Dynamic floors reported, not hidden: the 3σ-MAD / span floors computed in the control and positive-control runs are recorded. | Floor values per run, with span and data window, in the calibration report. | PASS (floors recorded on both sides: positive #16 median 20.115 mm/day; control-01 33.045; control-02 12.205) |
| C6 | Reproducibility: a second run on the same inputs, code revision and parameters returns the same mask and status. | Run identifiers for both runs and a mask comparison result. | PASS under v1.0 (measured manually; repeat #19 reproduced control-01 #17 exactly at mask level). C6 remains a manual operator step in the code |
| C7 | No unexplained code–policy difference: §2, as updated for any calibrated change, matches a fresh read of `run_aoi_wide_screen` on the pinned revision. | Reviewer sign-off naming the revision checked. | PASS (v2.0 matches code, enforced by `test_flagging_policy_matches_code`) |

If calibration fails any criterion, the policy stays at its current version, the failure is recorded in the next version, and the thresholds remain labelled uncalibrated. A failed calibration is a useful result; an unrecorded trial-and-error search is not, because a later reader cannot tell how many threshold sets were tried before one appeared to work. Any threshold change after seeing the pilot result restarts the calibration.

---

## 7. What freezing the policy means

Freezing is an administrative act with scientific consequences. A frozen policy is the version the analysis and the paper actually used, preserved so that a reader can re-run the same rule and obtain the same flag.

- **Versioning.** Drafts are v0.x and may change freely, with changes noted. The first frozen version is v1.0. Any later change to a threshold, a definition in §3, or an acceptance criterion creates a new frozen version (v1.1, v2.0 as appropriate) — a frozen version is never edited in place.
- **Pinning.** Each frozen version names the exact science revision, the exact file and function in §2, the calibration report, and the control areas it rests on. A frozen policy that does not pin its code is not reproducible.
- **Change control.** A proposed change states its reason, its expected effect on both stable ground and the positive control, and is approved by the owner before it is run. It takes effect only after §5–§6 are re-run for the affected thresholds and a new version is issued.
- **Effect on earlier results.** Results produced under an earlier version keep that version label. They are not silently re-described under a newer policy; if they are re-run, both versions are reported.
- **Recording.** Every flagged output records the policy version that produced it. The screen summary carries `flagging_policy.version` and `flagging_policy.status`; Stage 2 outputs carry the same.

### How the paper cites it

The paper should cite the policy the way it cites data or code: by name, frozen version, date of freeze and pinned science revision — "SARGuardian Flagging Policy v2.0 (frozen 2026-12-03), applied at science revision 006d4cd" — with the mask, run status and calibration report available as supplementary material. The paper must not cite a v0.x draft as its method, must not quote the §4 figures (0.33, 9.2 and 32.0 mm/day) as thresholds enforced by the screen, and must describe the Langtang 3.708 mm/day figure as AOI-wide unless and until a verified flagged-only stage produces a flagged-only figure under a frozen policy.

---

## 8. Open decisions — status at freeze

| # | Decision | Status at v1.0 |
|---|---|---|
| D1 | Single science revision. Which one revision does the policy — and all calibration — pin to? | **RESOLVED.** `006d4cd1485cf80e509eaf8717c12e9c6390ac09`, the single promoted revision (PR #15 merged 2026-12-01). |
| D2 | False-positive target. What measured stable-ground false-positive rate is acceptable for a freeze (Criterion C3)? | **RESOLVED.** Target approved by the owner 2026-12-02: zero flagged components on each control polygon; pooled rate reported as flagged components per km² alongside. Under v1.0 the target FAILED (control-01 flagged 1 component); the same target applies to the v2.0 re-run. |
| D3 | Control areas. Which stable-ground areas, how many, and on what independent evidence of stability? | **RESOLVED.** Polygons approved by the owner 2026-12-02 (LANGTANG-CONTROL-01 3.033 km², LANGTANG-CONTROL-02 2.543 km²) and run under v1.0 as #17, #18 and repeat #19. The same polygons are the controls for the v2.0 re-run. |
| D4 | P05023 acknowledgement. Does the owner record, in this policy's history, that the byte-identical replay invariant was relaxed? | **RECORDED.** Under Option A (chosen 24 Nov 2026) the P05023 pin was split into source and promoted blob maps and the retry fixes were kept. That deliberately relaxes the byte-identical replay invariant and touches the paper-claim decision. Calibration reproducibility (C6) is therefore claimed in the split-pin terms, not as byte-identical replay. |
| D5 | Flagged-only stage. When the flagged-only velocity stage is built, does it become part of this policy or a separate policy? | **RESOLVED.** Stage 2 is a separate contract artifact (`stage2-flagged-velocity-contract-v1.0.md`), implemented in `engines/find-displacements/stage2/`. This policy references it; it does not contain it. |
| D6 | Approval of the record. Are §2–§4 an accurate record of the code and its limits as they stand? | **VERIFIED AT FREEZE.** The record was checked against a fresh read of the code at freeze time (main `1a8d115c`, science `006d4cd`) and is enforced by `test_flagging_policy_matches_code`. Owner countersignature of the freeze is in §9. |

---

## 9. Owner sign-off (freeze)

| Item | Entry |
|---|---|
| Frozen by | Policy v2.0 issued by owner decision 2026-12-03 (raise `minimum_component_pixels` 10 → 12 and re-run the three controls); change implemented in this PR, on main `1a8d115c` |
| Reviewed by (owner) | |
| Date | |
| Decisions recorded (D1–D6) | As in §8 |
| Freeze approved? | Yes — v2.0 is frozen as an **uncalibrated** policy. Freeze approves the record, not a calibration. The v2.0 threshold set has now been run against stable ground (FD-20–FD-22, 2026-12-03; zero components on both controls), but it stays uncalibrated until the formal re-computation with `calibrate_flagging.py` is run and recorded and the calibration report verdict changes from NOT_CALIBRATED. |

---

## Provenance and limits of this document

This document was built from v1.0 (frozen 2026-12-01), a fresh read of the code at freeze time, the measured v1.0 calibration outcome (control runs #17, #18, #19; 2026-12-02), and the owner decision of 2026-12-03. The only threshold change from v1.0 is `minimum_component_pixels` 10 → 12; every other value, and the stable-ground design, calibration criteria and freeze procedure in §5–§7, are carried over from v1.0. No threshold value, calibration result or detection rate beyond those sources has been added. The 44.49 mm / 3.708 mm/day figures are recorded only with their Open rate definition and are not validated under `006d4cd`.
