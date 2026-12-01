# Flagging Calibration Report — Policy v1.0

| Field | Detail |
|---|---|
| Document | Flagging Calibration Report v1.0 |
| Date | 2026-12-01 |
| Policy | SARGuardian Flagging Policy v1.0 (frozen 2026-12-01), science revision `006d4cd` |
| Calibration status | **NOT_CALIBRATED** — the control run has not been performed. This report records what was measured from real stored data, what is still missing, and exactly what a re-run must supply. Nothing here is a calibration result. |
| Machine-readable form | `flagging-calibration-report-v1.0.json` (same directory) |
| Positive-control stats | `langtang-positive-control-stats-2026-12-01.json` (same directory) |
| Proposed control polygons | `langtang-stable-ground-control-proposed.geojson` (same directory) |
| Machinery | `engines/find-displacements/calibration/calibrate_flagging.py`, `engines/find-displacements/calibration/stable_ground_control.py` |

---

## 1. What this report is

Calibration is a single, pre-registered exercise (policy v1.0, §6). This report is its first instalment: the machinery is implemented and tested, the positive-control side is measured from real stored data, the control polygons are proposed from real terrain data — and the control run itself is still pending, because it needs a new workflow run through the Find Displacements Stage 1 chain, which cannot be dispatched from here. A report that claimed a calibration without that run would be inventing results. This one states, criterion by criterion, what is measured and what is not.

---

## 2. Criterion status

| # | Criterion | Status | Evidence |
|---|---|---|---|
| C1 | Stable-ground control completed on the approved areas with the identical stack and pinned revision. | NOT_RUN | No control run exists. Proposed polygons: `LANGTANG-CONTROL-01` (3.033 km²) and `LANGTANG-CONTROL-02` (2.543 km²), proposed, owner approval pending (D3). |
| C2 | False-positive rate measured on stable ground, as flagged pixels and components per unit area, denominator stated. | NOT_RUN | No screen summary exists for either side. The machinery (`control_metrics`) is implemented and tested on synthetic summaries. |
| C3 | Owner-approved target for that rate is met, or the threshold set is revised and C1–C2 repeated. | OPEN_TARGET_NOT_APPROVED | Target proposed (zero flagged components per control polygon); owner approval pending (D2). |
| C4 | Positive control retained: the calibrated set still flags the Langtang moving area. | PARTIAL | The Langtang job exists and succeeded (§3). Its screen mask is not stored in Supabase, so retention is unproven until a re-run. |
| C5 | Dynamic floors reported, not hidden. | PASS | Reader floors recorded for the job's 12 GOFF pairs (§3) and for the stored scar/AOI floors (§4). |
| C6 | Reproducibility: a second run returns the same mask and status. | NOT_RUN | No second run exists. |
| C7 | No unexplained code–policy difference. | PASS | Policy v1.0 matches a fresh read of the code on `006d4cd`, enforced by `test_flagging_policy_matches_code`. |

**Verdict: NOT_CALIBRATED.** The policy stays at v1.0 with its uncalibrated label. No threshold changes.

---

## 3. Positive control — measured (Langtang job)

**Source.** Supabase project `qbmhpdprvxssqinnommz`, `public.displacement_jobs`, job `3cb81f99-f23c-434f-973d-3706a56ff776` (Langtang, Gosaikunda-04, 2026-06-20 to 2026-08-23, GitHub run 42446501203), queried 2026-12-01. State `succeeded`, stage `completed`, scientific status `PASS`, 12 GOFF + 11 GUNW products. Diagnostics record `actual_science_commit = expected_science_commit = 006d4cd1485cf80e509eaf8717c12e9c6390ac09`. Per-product rows are stored verbatim in `langtang-positive-control-stats-2026-12-01.json`.

**Reader floors (detect_floor_mm_day, 3σ-MAD / span), 12 GOFF pairs:**

| Product | Floor (mm/day) | Range MAD σ (mm) | Azimuth MAD σ (mm) | Span (days) | Valid px |
|---|---|---|---|---|---|
| GOFF-001 | 20.19 | 80.77 | 342.34 | 12 | 117,934 |
| GOFF-003 | 19.09 | 76.34 | 148.81 | 12 | 117,913 |
| GOFF-005 | 97.77 | 391.06 | 584.43 | 12 | 11,394 |
| GOFF-006 | 80.26 | 321.02 | 435.60 | 12 | 94,841 |
| GOFF-008 | 16.80 | 67.21 | 437.84 | 12 | 119,890 |
| GOFF-010 | 106.45 | 425.80 | 401.27 | 12 | 11,614 |
| GOFF-012 | 55.01 | 220.04 | 350.82 | 12 | 98,073 |
| GOFF-014 | 13.07 | 52.26 | 452.28 | 12 | 125,519 |
| GOFF-016 | 20.04 | 160.34 | 458.91 | 24 | 13,871 |
| GOFF-018 | 8.55 | 68.41 | 164.85 | 24 | 113,698 |
| GOFF-020 | 8.09 | 64.69 | 84.44 | 24 | 122,103 |
| GOFF-022 | 77.38 | 309.53 | 831.20 | 12 | 12,045 |

Summary: floors min 8.09, median 20.12, max 106.45, mean 43.56 mm/day. Range MAD σ median 120.56 mm; azimuth MAD σ median 418.44 mm. Total valid pixels 958,895. Four pairs (GOFF-005, -010, -016, -022) carry only ~11–14k valid pixels against ~118–126k for the others, and three of those four also carry the highest floors — low support and high floors travel together, which is why the screen's per-pair floor rule (not a single global floor) matters.

**What this does not show.** These are per-pair reader floors, not flagged rates. They do not say how many pixels the screen flags, because the job's screen mask is not stored in Supabase (its `artifact_url` is null; the mask lives only in the Drive result bundle `aoi-derived-results.zip`). C2 and C4 therefore stay unmeasured until the re-run in §6.

**The 44.49 mm / 3.708 mm/day figures.** They do not appear in this job's stored per-product statistics (GOFF-001, the closest product, records a 37.15 mm median and 3.096 mm/day). Their rate definition is Open: 44.49 mm over the 64-day window is ≈ 0.70 mm/day, so 3.708 mm/day must come from a different pair interval or estimator. They are recorded here only as AOI-wide context and are **not** validated under `006d4cd`.

**GUNW pixel stack.** The job's diagnostics record the pixel stack as `WITHHELD_NO_COMPATIBLE_REPEATED_NETWORK` (11 exact networks, 0 with 2+ pairs). That is a Stage 2 input constraint, recorded in the Stage 2 contract: a GUNW OLS velocity cannot be computed from this job's pairs, and Stage 2 must withhold it rather than substitute an AOI-wide value.

---

## 4. Stored source outputs — measured (second dataset)

**Source.** The immutable `006d4cd` snapshot, `migration/source-snapshots/nisar-pins/006d4cd/outputs/` (read-only; snapshots untouched). These are the source repository's own research outputs for the Langtang area, not the Supabase job — a second, independent window on the same terrain.

- **GOFF reader floors, Nov–Dec 2025 window** (`goff_stats_langtang.csv`, 44 pairs): min 7.05, median 39.55, max 199.15, mean 62.35 mm/day. Range MAD σ median 158.19 mm; azimuth MAD σ median 237.82 mm. Spans 12 and 24 days. The median floor here (39.55) is about twice the job's (20.12) — different window, different noise — which is why floors must be quoted per run, never as a policy constant.
- **Local floors at the scar, Jun–Aug 2026 window** (`local_floor_scar.csv`, 8 pairs): min 7.80, median 35.00, max 54.10 mm/day. AOI floors for the same pairs: min 8.87, median 21.02, max 24.50 mm/day. The scar's local floors run higher than the AOI floors in 7 of 8 pairs — the moving area is noisier than the AOI average, as expected for steep, changing ground.
- **Time series** (`ts_gunw_langtang.csv`, `ts_goff_cand4_common.csv`): the stored GUNW series for the Jun–Aug 2026 window (ASC path 98, component 2: 0.0, 48.77, 3.21, 41.33, 76.41 mm at 0/12/24/36/60 days; DESC path 48, component 2: 0.0, 16.59, 41.72, 36.42, 16.66 mm) carries no per-epoch uncertainties; the GOFF candidate-4 series does (error_mm 45.77–85.62 mm). Stage 2 treats a series without uncertainties as unusable for a velocity-with-uncertainty claim unless it computes the uncertainty itself — see the Stage 2 contract.

---

## 5. Proposed control polygons — method and result

**Method** (`engines/find-displacements/calibration/stable_ground_control.py`). Inputs are the stored Langtang sensitivity grid (825 cells: lat, lon, elev, slope, aspect), the four DETACHMENT-like scar candidates, and the 12 dam-site points. A cell qualifies when it is inside the Langtang job AOI, its slope lies inside the grid's interquartile range (27.7–44.9°), it is at least 1,000 m beyond the mapped edge of every DETACHMENT-like scar (edge = equivalent disc radius from the stored scar area), and at least 500 m from the dam-site river corridor (dam sites chained into corridor polylines, broken where the gap exceeds 6 km so no segment is invented across unrelated ground). Qualifying cells are clustered (4-connectivity, matching the polygoniser) and each cluster becomes the union of its cells — a single-ring, hole-free polygon. Every proposal is validated by the same module (inside AOI, area, cell-membership checks).

**Result (PROPOSED — owner approval pending, policy D3):**

| Control | Area | Cells | Mean slope | Mean elev | Nearest scar edge | Validation |
|---|---|---|---|---|---|---|
| LANGTANG-CONTROL-01 | 3.033 km² | 31 | 37.3° | 5,299 m | 1,128 m | PASS |
| LANGTANG-CONTROL-02 | 2.543 km² | 26 | 36.8° | 3,803 m | 4,304 m | PASS |

Polygons and their AOI WKTs are in `langtang-stable-ground-control-proposed.geojson`. Both are inside the job AOI, both have slopes inside the terrain interquartile range (comparable, not artificially easy), and both are clear of the detachment scars and the river corridor. Limits: the sensitivity grid covers only the central AOI (lat 28.246–28.327, lon 85.462–85.564), so both controls sit in that central band; a control outside it would need terrain data the owner must supply. The polygons are proposed, not approved — the owner must approve the exact polygons before the control run.

---

## 6. What a re-run must supply

A full calibration (criteria C1–C6) needs a new workflow run. This task cannot dispatch one. The re-run must supply, for each approved control polygon and for the positive control:

1. **Control runs.** One Find Displacements Stage 1 job per approved control polygon, same dates (2026-06-20 to 2026-08-23), same product types, same pinned science revision (`006d4cd`), policy v1.0 parameters. Retain `screen-summary.json` and `persistent_candidate_mask.tif` per control, with run status, and store the control job records in Supabase labelled as controls.
2. **Positive-control re-run.** The Langtang job configuration under policy v1.0 on `006d4cd`, with its screen mask stored in Supabase alongside the job (the historical job's mask is not in the database).
3. **Reproducibility pair (C6).** A second run of one control on the same inputs, code revision and parameters, with a mask comparison (identical mask SHA-256).
4. **Pixel area (m²)** of the mask raster grid, so flagged density can be reported per km² as well as per valid pixel.
5. **Owner-approved C3 target** (criterion C3) recorded **before** the calibration run, not after seeing its results.
6. **Threshold sensitivity.** If any threshold set is varied, the control and the positive control are re-run together at each set, and the sensitivity analysis in `calibrate_flagging.py` is run over the resulting summaries. A threshold set that passes only one side is not calibrated.

When those arrive, the calibration is re-run with `calibrate_flagging.py`, the criteria table in §2 is updated from its output, and a calibrated policy version (v2.0) is issued if and only if every criterion passes. If any criterion fails, the policy stays at v1.0, the failure is recorded here, and the thresholds remain labelled uncalibrated.
