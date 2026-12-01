# Stage 2 Contract — Flagged-Only Velocity Measurement

## Version 1.0

| Field | Detail |
|---|---|
| Document | Stage 2 Contract v1.0 |
| Date | 2026-12-01 |
| Status | **FROZEN v1.0** (with the flagging policy v1.0) |
| Science revision | `006d4cd1485cf80e509eaf8717c12e9c6390ac09` |
| Flagging policy | SARGuardian Flagging Policy v1.0 (frozen 2026-12-01) |
| Implementation | `engines/find-displacements/stage2/stage2_flagged_velocity.py` — `run_stage2` |
| Wiring | `engines/find-displacements/tools/aggregate_aoi_run.py` — runs after the Stage 1 screen; results in `stage2_flagged_velocity` of the run summary and in `stage2-result.json` |

---

## 1. What Stage 2 is

Stage 1 finds displacements across the whole AOI and flags persistent candidates. Stage 2 takes a flagged polygon as its input, restricts a dense time series to that polygon, and returns velocity and uncertainty for the flagged area alone. It is a distinct pipeline stage with its own contract, inputs and outputs — not a re-labelling of the AOI-wide velocity.

**Input.** One flagged polygon (a GeoJSON feature from the Stage 1 screen's `candidates.geojson`), plus its policy version and originating job; the Stage 1 result rows with their retained export rasters; the AOI WKT. A polygon that is not a single closed ring, or that has holes or multiple rings, is rejected with `INVALID_FLAGGED_POLYGON` — the same polygon contract as the web app's `investigation.ts`.

**Output.** Per flagged polygon: the mask raster (SHA-256 recorded), GOFF interval rates, GUNW LOS OLS velocities, each with uncertainty, the pixels and pairs used, and the limits. Written to `stage2-result.json` next to the Stage 1 outputs, and carried into the run summary as `stage2_flagged_velocity`.

---

## 2. The restriction, honestly

Pixels outside the flagged polygon contribute nothing to any estimate. The restriction is enforced by construction: every statistic is computed on `(mask & valid)` only, where the mask is the flagged polygon rasterised onto the raster's own grid. The mask raster is written out (1 = inside, 0 = outside, 255 = outside AOI) with its SHA-256 in the output, so a reviewer can re-read the mask and verify that no outside pixel entered the estimate. The mask is a recorded artefact, not a plotting choice.

All rasters for one polygon must share one grid (same CRS, shape and transform, as in the Stage 1 screen). A raster on a different grid is withheld for that series (`INCOMPATIBLE_GRID_SERIES_WITHHELD`), never resampled silently into the stack.

---

## 3. Estimators — reused, not reinvented

### GOFF interval rates

Per pair, per series: the relative median offset — the inside-polygon median minus the same-pair AOI-background median (valid AOI pixels outside the polygon) — for range and azimuth separately, divided by the pair span in days. The pooled rate is the inverse-variance-weighted mean of the per-pair magnitude rates, labelled as a window-average rate, not an instantaneous rate.

- The background subtraction is the measurement: InSAR measures displacement relative to a reference, and the per-product arbitrary offset cancels in the difference. The raw inside median and the background median are both recorded, so the correction is auditable.
- Uncertainty: the standard error of the median, `1.2533 × (1.4826 × MAD) / √n`, per component, propagated to the magnitude and the rate. The 95% interval is reported beside every rate.
- The pooled rate is a magnitude, so it is non-negative by construction: a noise-only rate is a small positive number, not zero. The signed per-component medians are the quantities tested against zero; a noise-only control is expected to have a pooled rate far below the reader floor (verified in tests at ~0.03 mm/day against floors of 8 mm/day and above).
- A pair whose rate is below its reader `detect_floor_mm_day` is reported as `BELOW_FLOOR` with its value and uncertainty — not as zero, not hidden.
- A pair with fewer than 10 valid inside pixels is `INSUFFICIENT_INSIDE_SUPPORT`; fewer than 100 valid background pixels withholds the relative measurement (`WITHHELD_NO_BACKGROUND`).

### GUNW LOS OLS velocity

Per pair: the inside-polygon relative median LOS displacement (same background subtraction). Pairs are grouped by their exact network key (direction, path, frame, subswath, bandwidth, polarisation, CRID, product — `timeseries.Pair.network_key`), and each connected epoch component is inverted with the existing `timeseries.invert_component` (least-squares cumulative displacement, with its rank-deficiency and ill-conditioning refusals). The velocity is the linear fit over the component, in mm/day and mm/year, with its standard error and 95% interval, plus the cumulative series with per-epoch errors. A jackknife (leave-one-out) is run when at least four usable pairs exist, and its robustness verdict is recorded.

- If a network has no repeated component (as in the Langtang job, where the pixel stack reports `WITHHELD_NO_COMPATIBLE_REPEATED_NETWORK`), the GUNW velocity is `WITHHELD_NO_COMPATIBLE_REPEATED_NETWORK`. No substitute is computed.
- If the inversion refuses (rank-deficient, ill-conditioned, too few epochs), the component is withheld with the reason.
- If the velocity has no data-derived uncertainty (exactly determined network, zero residual degrees of freedom), it is `WITHHELD_NO_UNCERTAINTY`. The point estimate is kept only as a labelled withheld diagnostic, never presented as a velocity.

### Never mixed

GUNW LOS OLS rates and GOFF interval rates are reported in separate sections, in their own units and meanings, and are never averaged into a single number that is neither.

---

## 4. Uncertainty is mandatory

Every headline number carries its uncertainty beside it. A velocity without a computable uncertainty is withheld, never reported bare. This is a property of the output contract, enforced by the code: the `MEASURED` status is only reachable when the standard error is finite and positive.

---

## 5. Inverse velocity — decided: withheld

Inverse-velocity (failure-time) analysis exists in the science tree (`science/nisar-core/src/inverse_velocity.py`) and is currently withheld there: its `analyse_block` withholds a failure-time forecast without sufficient pre-failure acceleration evidence. Stage 2 **keeps it withheld**. Reasons:

1. The Langtang event has already occurred (26 August 2026); a failure-time forecast is not the question Stage 2 answers.
2. A forecast would need a pre-registered acceleration criterion and a pre-failure window; neither exists for this stage.
3. Including it silently would present a forecast as a measurement.

Revisit only with an explicit owner decision and a pre-registered acceleration criterion. Silence was not an option; this section is the record.

---

## 6. Limits inherited by every Stage 2 output

- **No three-dimensional displacement.** GOFF range and along-track values are offset components; GUNW LOS is a single line-of-sight component. No 3-D vector is inferred.
- **The detect_floor reader sits outside the engines.** Per-pair reader floors are read from the product statistics and reported as detection context; Stage 2 does not recompute them and does not use them as a measurement threshold.
- **The AOI-background reference is not independently verified stable ground.** It is the median of valid AOI pixels outside the flagged polygon for the same pair. If a second moving area occupies a large fraction of the AOI, the background median is contaminated; the background pixel count and robust sigma are recorded so that contamination is visible.
- **Reference stability is not independently verified** unless independent evidence exists (repository guardrail).
- **PASS means structural/provenance checks passed**; it is not independent geophysical validation (repository guardrail).

---

## 7. Failure behaviour

- Stage 2 runs after the Stage 1 screen inside `aggregate_aoi_run.py`. If Stage 2 raises, the run records the failure and the summary status becomes `PARTIAL` (the Assemble gate exits 1) — a green outer job is invalid if a required inner stage failed. Stage 2 is additive: if it is disabled, Stage 1 behaviour is unchanged.
- Zero flagged polygons is `NO_FLAGGED_POLYGONS`: no velocity is measured, and that is not a measurement of zero motion.
- A polygon whose estimators are all withheld is `WITHHELD_ALL_ESTIMATORS` with per-estimator reasons — a usable scientific result (a null with reasons), not an error.
- An invalid flagged polygon is recorded as `INVALID_FLAGGED_POLYGON` and does not stop the other polygons.

---

## 8. Tests

- **Flagged-only measurement.** A synthetic patch inside the flagged polygon and an opposite-sign patch outside it: the GOFF interval rate reflects the inside patch only.
- **Uncertainty always present.** Every `MEASURED` velocity carries a finite standard error and a 95% interval; a velocity without one is withheld.
- **Stable-ground control.** Noise-only rasters return no measurable velocity above their uncertainty.
- **GUNW withheld.** A network with no repeated component withholds the OLS velocity with the reason, and does not substitute an AOI-wide value.
- **Mask audit.** The written mask raster is re-read and compared against the polygon: 1s only inside it.
- **Polygon contract.** Holes, multipolygons and unclosed rings are rejected.
