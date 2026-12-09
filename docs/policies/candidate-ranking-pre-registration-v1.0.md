# SARGuardian Candidate Ranking Pre-registration v1.0

- **Status:** FROZEN, 2026-12-10. **Owner:** Moshiour Rahman Sarker.
- **Machine-readable record:** `candidate-ranking-pre-registration-v1.0.json`
  (same directory). The JSON is the frozen record; this file is its readable
  companion. If they disagree, the JSON governs.
- **Applies to:** the next Find Displacements validation run dispatched after
  2026-12-10, and any later run that claims to validate the candidate
  ordering defined here. It does **not** apply retrospectively to FD-23,
  FD-24, FD-27 or FD-28: those runs were evaluated post hoc and cannot pass
  this protocol.
- **Code base:** `moshiour0/SARGuardian-Monorepo` main
  `c9f5862f301399a00815b2fd4d8d4c0f34775c05`. Flagging policy v2.0, Stage 2
  contract v1.1, science revision `006d4cd`.

## Why this is a separate record

Flagging Policy v2.0 (frozen 2026-12-03) forbids in-place edits: any change
to a threshold, the flagged definition, or an acceptance criterion creates a
new version. This pre-registration adds acceptance criteria (the validation
bars below) for a future ranking, so it is frozen here as a standalone
record instead of by editing v2.0. Policy v2.0 still governs flagging (what
counts as a flagged candidate); this record governs only the candidate
ordering to be validated and the bars it must pass before the list may be
called a ranking.

## Ordering key (single key, no composite)

Home-series inverse-variance pooled GOFF rate, mm/day, descending — the
Stage 2 pooled estimator exactly as implemented in
`engines/find-displacements/stage2/stage2_flagged_velocity.py` (lines
470–487), applied to the polygon's home series only. Input: per-pair
interval rates and standard errors from `stage2-result.json`
(MEASURED/BELOW_FLOOR pairs with finite SE > 0 only). No cross-track
averaging, no max-pair substitution. Units: mm/day throughout.

**Tie-breaks, in order:** (1) more usable home pairs first; (2) smaller
pooled SE first; (3) larger `pixels_approx` first; (4) candidate ID
ascending.

**Missing-data rules:** a polygon with no usable home pair has no rate and
is listed **after** all rated polygons, in file order, explicitly marked
"no velocity — unranked", never zero-filled and never silently dropped. A
polygon whose home series is WITHHELD on a cross-track has no cross-track
rate; that is reported, not imputed.

**Track rule:** the ordering is per home series and must be labelled with
the track (e.g. "ordered by A098 home rate"). A track-independent ordering
does not exist while cross-track rates are uncorrelated; do not present one.

**Displayed alongside each position** (separate columns, never fused): home
rate with 95% CI; usable pair count; home series/track/CRID;
`pixels_approx`; persistence median; mean cross-pair directional coherence;
RGI ice fraction (context, not a score); and the leave-one-pair-out rank
range once the LOO computation is part of the pipeline.

**Prohibited:** no arbitrary weights, no composite score, no risk
probability, no hazard score, no "priority score" of any kind.
Movement-anomaly priority, evidence quality, hazard context and
expert-review priority stay separate and must not be fused into one number.

Until the bars below pass on a new independent run, the ordering is a
display ordering for review, with its key and its limits stated on the page.
It is **not** a validated ranking and must not be described as one.

## Sensitivity analysis that must accompany it

- Leave-one-pair-out re-pooling and re-ordering: report the rank range of
  every Top-10 candidate and flag any Top-5 candidate whose rank moves by
  more than 5 positions.
- Lower-CI-bound ordering alongside the point-rate ordering; report where
  they disagree.
- Cross-track rank table for every Top-10 candidate (its rank under each
  measured series).

## Relevance labelling

- **A (primary):** positive = the candidate the evidence establishes as the
  source-area signal (FD-23: A098-C009 only).
- **B (sensitivity):** positives = any polygon overlapping the published
  source outline (FD-23: C009 + C023). Reported side by side with A; the
  geometric labelling is the honest stress test because a movement ordering
  cannot surface a quiet polygon inside the source.
- Polygons with no established source association are **unlabelled, not
  negatives**. Metrics are recall-style only, never a false-positive rate.

## Validation protocol — the seven bars

1. **Pre-registration:** the key, tie-breaks and missing-data rules above
   frozen in this record before the next validation run is dispatched; no
   post-hoc key changes. — **FROZEN 2026-12-10 in this record.**
2. **Independent positive(s):** at least one further run with an
   independently established source-associated candidate (a second event, or
   a held-out site with a published source), labelled before the ordering is
   computed. — **NOT TESTABLE with existing data** (FD-24/FD-27 are nulls,
   FD-28 is n = 1; no second positive run exists). Blocked on a new dispatch.
3. **Retrieval bar:** the source-associated candidate(s) in the Top-5 of the
   pre-registered ordering in that independent run (labelling A), with the
   LOO rank range reported. — **NOT TESTABLE until bar 2 is met.** Reference
   only (post hoc, not a pass): FD-23 labelling A Recall@5 = 1.0 (C009 rank
   3); labelling B Recall@5 = 0.5 (C023 rank 44).
4. **Stability bar:** no Top-5 candidate moves by more than 5 positions under
   leave-one-pair-out in that run. — **NOT TESTABLE prospectively until bar 2
   is met. On existing data the bar FAILS for the design target:** FD-23
   post hoc, three of the base Top-5 move by more than 5 (D048-C011 rank 1
   to 30, D048-C012 rank 2 to 8, D048-C007 rank 5 to 17).
5. **Track bar:** the ordering is reported per home series; if cross-track
   ranks of the Top-5 disagree by more than 10 positions, the ordering is
   reported as track-conditional, not general. — **NOT TESTABLE prospectively
   until bar 2 is met. Existing data already trigger track-conditional
   reporting:** FD-23 cross-track Spearman ρ 0.02–0.20, D149 has no rates at
   all in FD-23, C009 ranks 1/4/24 across A098/D048-BW2000/D048-BW4000.
6. **Negative control:** a held-out null site (Brienz-style) must still show
   no ranking claim — the ordering is a review aid, not a detection, and a
   null run must not be presented as ranked positives. — **NOT TESTABLE
   prospectively until a new held-out null run is dispatched under this
   pre-registration.** Existing nulls (FD-24, FD-27, Brienz FD-26) carry no
   ranking claim, which is the correct behaviour, but they were not run
   under this pre-registration.
7. **Claim bar:** only after bars 1–6 pass may the manuscript or dashboard
   describe the list as a validated prioritisation, and only with the track,
   the key, and the validation run cited. — **FAIL: bars 2–6 have not passed.
   No validated-prioritisation claim is permitted.**

## Paper note

Until bars 1–6 pass, the manuscript must describe the candidate list as
size-ordered (Stage 1 component-size order within each series block) with
per-candidate velocities attached, and must not describe the system as
ranking candidates.
