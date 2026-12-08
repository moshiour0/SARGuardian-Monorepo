# Brienz/Brinzauls held-out test — pre-registration protocol

**Protocol version:** 1.0 — frozen 2026-12-05
**Status:** PRE-REGISTRATION. No workflow has been dispatched, no screen has
been run, and no results exist. This document is written before any run and
must be committed unchanged before dispatch.
**Companion document:** `brienz-research-2026-12-05.md` (sources, rates,
coverage evidence, UNVERIFIED list).
**Language:** en-GB.

## 1. Question

Does the SARGuardian screen, under the frozen policy v2.0, flag the known
moving rock slope at Brienz/Brinzauls in the PROVISIONAL P05023 window — and,
if it flags it, does the flagged-only Stage-2 measurement agree with the
published rate? This is the paper's held-out test on rock: the policy was
calibrated on Langtang controls and the paper's only positive (C009) sits on
glacier ice. Brienz is the second site, on rock, with a published rate to
compare against.

**Pre-registered prediction (stated before any run): the expected outcome is a
null (§6).** The fastest published in-window rate is 3.4× below the window
floor, and the pre-registered expectation is that the screen will not flag the
known moving slope. The test is therefore a below-floor specificity test on a
known mover, and it bounds the screen's slow-rate limit. A null is a result,
not a failure, and is reported at full size (§8).

## 2. Area of interest and target box

**AOI WKT** (rectangle, lon/lat order, closed ring; validated with Shapely
2.2.0 — valid, simple, closed; area 65.32 km²):

```
POLYGON ((9.54 46.64, 9.65 46.64, 9.65 46.71, 9.54 46.71, 9.54 46.64))
```

The AOI covers the Brienz/Brinzauls DSGSD (approximately 10 km²; Häusler et
al. 2025) plus surrounding stable ground on all sides: south across the Albula
valley, north to the ridge, west beyond Vazerol, east beyond Surava. It
contains the verified anchors: village centre 46.66902° N, 9.59551° E; seismic
station BRIZ2 46.67868° N, 9.59269° E (on the instability); Vazerol 46.67023° N,
9.5776° E; Surava 46.6666° N, 9.61535° E; Lantsch/Lenz centre 46.68579° N,
9.56328° E.

**Target box WKT** (the pre-registered "known moving slope" for the overlap
test; area 12.72 km²):

```
POLYGON ((9.57 46.665, 9.62 46.665, 9.62 46.695, 9.57 46.695, 9.57 46.665))
```

The target box is my construction from the verified anchors and the published
DSGSD scale (approximately 10 km²). It is **not** a published outline — no
published DSGSD or sector outline polygon was found (research note §8 item 1).
It contains the village, BRIZ2, the slope directly above the village (upper
debris slope), the village terrace (*Rutschung Dorf*, extending toward Vazerol
and Surava), and the lower *Rutschung Berg* sectors. It is fixed here so the
overlap test cannot be redrawn after the result.

## 3. Frozen policy v2.0 (exact gates — paper §4, round 13)

Stage 1 is the AOI-wide displacement screen (GOFF only), target-free.
Flagging is the gate between Stage 1 and Stage 2. A component is flagged if
and only if all of the following hold:

| Gate | Threshold (v2.0) |
| --- | --- |
| Robust z (median-absolute-deviation outlier rule; Strozzi et al. 2002; Leys et al. 2013) | ≥ 4.0 |
| Displacement | ≥ 0.25 m |
| Coherence | ≥ 0.75 |
| Persistence | ≥ 2 pairs |
| Minimum component size | ≥ 12 pixels |

Policy v2.0 raises the minimum component size from 10 pixels (v1.0) to 12
pixels. v1.0 stays frozen. No gate may be changed for this run.

Stage 2 analyses movement and velocity only inside the flagged polygon, with
uncertainty mandatory. Method (contract v1.0): GOFF, per-pair relative median
inside the flagged polygon minus AOI background, divided by span; pooled
inverse-variance rate with 95% intervals.

Known Place follow-up, if a flag occurs: the same polygon is measured directly
against independently chosen stable reference polygons inside the AOI, with the
reference bias subtracted per pair; agreement across references is the
confirmation test. Reference rule R (paper §4) applies identically: a single
velocity is quoted only if (i) at least two references' window-mean median
rates lie within 20% of their mean, and (ii) on every usable pair the target
displacement exceeds the spread between the agreeing references' own bias
vectors by a factor of two or more. If no pair of references satisfies both
clauses, no velocity is quoted. Reference polygons are drawn in stable ground
inside the AOI (south of the Albula, or on the ridge north of the slide), and
their coordinates are recorded in the run record.

## 4. Dispatcher and exact inputs

- **Workflow:** `.github/workflows/sarguardian-aoi-wkt-dashboard.yml` (the
  correct FD dispatcher; do NOT use `sarguardian-aoi-wkt-dispatcher.yml`).
- **Dispatch route:** the API dispatch endpoint (same route FD-24 used), with
  `GITHUB_ACTIONS_TOKEN` from Vercel (project sar-guardian-monorepo-api,
  Production environment). No new secrets.
- **Run record:** record the dispatch in `displacement_jobs` first (INSERT as
  `queued`, flip to `dispatching` BEFORE dispatching), as for FD-23/24/25.
  The run takes the next free FD number at dispatch time (FD-25 is taken by
  Spitze Stei; the FD-24 re-run takes the next number first if it is
  dispatched before this run — do not fix a number here).
- **Inputs (same shape as the FD-24 re-run spec):**
  - AOI WKT: §2 above, exactly as written.
  - Window: **8 August – 30 September 2026** (same as FD-24).
  - Policy: **v2.0** (the frozen policy file is unchanged).
  - Science revision: the current pinned revision at dispatch time; record it
    in the run record (FD-24 used
    `006d4cd1485cf80e509eaf8717c12e9c6390ac09`). Do NOT silently replace a
    pinned revision — if the pin has moved since FD-24, note the change in the
    run record and in the paper's §S12 mapping.
  - Settings: same as FD-24 — **full-aoi-baseline, derived-only**.
  - Release: **PROVISIONAL P05023**. VALIDATED P05036 does not cover this
    window (acquisitions only from 19–22 October 2026; verified by ASF query
    2026-12-05 — research note §5).
- **Expected outputs:** a run id with status `COMPLETED`; `stage2-result.json`
  with a `flagged_polygon` for every flagged polygon, per-pair home-series
  rates, and the same schema/contract versions as FD-23's re-run output; the
  screen-level `candidates.geojson`; dashboard placement of the run's data file
  on the flagged-areas page (same route as PR #27 for FD-23) once the result is
  accepted.
- **Coverage note for the record:** ASF returns 17 distinct GOFF pairs
  overlapping the window over the AOI — ascending A144/F025 and A043/F025,
  descending D109/F065 and D037/F065 (research note §5). Two pairs span the
  permanent instrument data gap (27 July – 10 August 2026) and are 24-day
  pairs (A043 23 Jul – 16 Aug; D109 27 Jul – 20 Aug). Which pairs the workflow
  ingests is the dispatcher's behaviour, as for FD-23/24/25; the run's product
  list is recorded after dispatch, not assumed here.

## 5. Published comparison rates (frozen before the run)

Source: *Informationsbulletin zum Brienzer Rutsch* No. 135, 14 August 2026
(Gemeindeführungsstab Albula/Alvra), the bulletin that opens the run window.
Method: GNSS + robotic total station + permanent ground-based SAR network
(Manconi et al. 2024). Values are sector rates for the preceding one to two
weeks, stated as "ca."; **no formal uncertainties are published**. Direction:
southward, down-slope toward the village and the Albula valley (EGU25-17802:
sliding planes dip southward at 50°/25°). Full bracket (bulletins 133, 134,
135, 139) in the research note §3.

| Sector | Published rate (bulletin 135) | mm/day |
| --- | --- | --- |
| Upper debris slope (*obere Schutthalde*) | ca. 1.0 m/yr, decreasing | 2.74 |
| Plateau | ca. 0.9 m/yr, decreasing | 2.46 |
| West | ca. 0.6 m/yr, decreasing | 1.64 |
| Caltgeras | ca. 0.15 m/yr, stagnating | 0.41 |
| Village (*Rutschung Dorf*) | < 0.05 m/yr, stagnating | < 0.14 |

Pre-window maximum (bulletin 134, 17 July 2026): upper debris slope ca.
2.5 m/yr = 6.84 mm/day. The comparison value for any flagged polygon is the
published rate of the sector that polygon overlaps; where a polygon overlaps
more than one sector, the comparison uses the fastest overlapped sector's rate
and the overlap with each sector is stated.

## 6. Pre-registered prediction: a null is expected

Three independent checks, all computed from the frozen §5 rates and the frozen
§3 gates before any run:

1. **Rate vs noise floor.** The fastest in-window rate (2.74 mm/day) is 3.4×
   below the 9.2 mm/day window floor and 11.7× below the 32.0 mm/day
   one-pixel floor (paper §4, Supplement §S4).
2. **Displacement vs gate.** A 12-day GOFF pair accumulates 0.033 m at
   2.74 mm/day — 7.6× below the 0.25 m gate. The longest pairs in the window
   (24-day, gap-spanning) accumulate 0.066 m at the in-window rate and
   0.164 m at the pre-window maximum of 6.84 mm/day — still below the gate.
3. **Rate vs demonstrated detection limit.** Step-7 injection detects only
   ≥ 50 mm/day at 0.5 km²; 2.74 mm/day is 18× below that limit.

A flag on the known moving slope would therefore require either a wet-weather
transient far above anything quantified in the 2026 bulletins, or screen
behaviour the calibration and injection work did not show. **The expected
outcome is a null: no flagged polygon overlapping the target box.** This
prediction is part of the protocol, not a post-hoc reading of the result.

## 7. Acceptance criteria (stated before any run)

**Definitions.** A flagged polygon "overlaps the known moving slope" if it
intersects the target box (§2). A flagged polygon "adjacent" to the slope lies
inside the AOI, outside the target box, within 1 km of the box boundary; every
adjacent polygon is reported with its distance to BRIZ2 and to the box. The
rate comparison uses the §5 sector rate for the overlapped sector. The
tolerance is a factor of 2 (measured rate within [0.5×, 2×] the published
rate), chosen because the published values are "ca." values with no published
uncertainty. The direction check is that the measured displacement vector has
a southward component (azimuth between 90° and 270°), matching the published
southward, down-slope movement.

**PASS (detection).** All of the following hold: (a) Stage 1 flags at least
one polygon overlapping the known moving slope; (b) Stage 2 measures it with a
pooled rate inside the factor-of-2 tolerance of the published rate of the
overlapped sector; (c) the measured direction has a southward component;
(d) the run status is `COMPLETED` with 0 invalid polygons and 0 home
mismatches. A pass gives the paper its second positive, on rock.

**NULL (expected).** No flagged polygon overlaps the known moving slope, and
the run status is `COMPLETED` with 0 invalid polygons and 0 home mismatches.
A null is the pre-registered expected outcome (§6). It must be accompanied by
the gate diagnosis: for the target box, report the screen's per-sector
statistics (maximum robust z, maximum displacement, persistence) so the paper
can state *how far* below the gates the signal sits — the same style of gate
analysis as Supplement §S3.3 for Budhi. If the run outputs do not carry the
per-pixel diagnostics needed for that analysis, state that explicitly instead
of substituting an estimate. Flags elsewhere in the AOI, if any, are counted
and reported individually; the step-7 placebo rate is 0.012 flags/km² (95% CI
[0.0014, 0.043]), which for this 65.32 km² AOI is an expectation of about 0.8
false flags (95% CI 0.1–2.8) — measured on gentle, low, ice-free ground and
therefore indicative only for this steep alpine AOI. A count near or below
that expectation supports the null reading; a count far above it is reported
as a false-flag excess, not hidden.

**MISMATCH.** Any of the following: (a) a flagged polygon overlaps the known
moving slope but its Stage-2 pooled rate lies outside the factor-of-2
tolerance of the published sector rate; (b) it overlaps but its measured
direction has no southward component; (c) it overlaps but the displacement is
attributable to a different process — in particular the drainage-tunnel
construction settlement (the bulletin records up to about 15 cm of settlement
in the meadows toward Vazerol, directly above the tunnel; a flag there is a
real displacement but not the landslide, and is reported as an attribution
mismatch, not a pass); (d) the run status is not `COMPLETED`, or polygons are
invalid or home-mismatched — in which case the run is not accepted at all and
the failure is diagnosed before any re-dispatch, exactly as for FD-24.

**What does not count.** A flag adjacent to (but not overlapping) the target
box is neither a pass nor a null by itself: it is reported with distances and
the overlap test is not redrawn to include it. A wet-weather transient flag
that appears in only one pair fails the persistence gate by construction and
is not a pass. No threshold, gate, window, AOI, target box or policy change
may be made on the basis of the result (§9).

## 8. What the paper will report for each outcome

**Pass.** A new case section in the §8/§9 style, plus a Table 1 row: the
flagged polygon(s), the Stage-2 pooled rate with its 95% interval, the
published sector rate, the factor between them, the direction, and the Known
Place outcome under rule R. The paper gains its second positive, on rock, and
the abstract and §12 verdicts are updated to say so. The comparison states the
bulletin values are "ca." values with no published uncertainty.

**Null (expected).** Reported at full size as a limit, in the main text — not
in the supplement alone and not as a footnote. The section states: the screen
did not flag the Brienz slope at 2026 rates; the fastest published in-window
rate (1.0 m/yr ≈ 2.7 mm/day) sits 3.4× below the window floor and the
demonstrated detection limit is 50 mm/day at 0.5 km²; the gate diagnosis
(maximum robust z, displacement and persistence over the target box) is given;
the number of flags elsewhere in the AOI is stated against the placebo
expectation. The paper's verdict becomes: the screen resolves fast coherent
motion (Langtang C009, 206 mm/day) and does not resolve slow motion at the
few-mm/day level on rock; the "second positive" remains missing and the
rock-slope detection claim is not made. The null also bounds the screen's
slow-rate limit with a known mover — that bound is the scientific yield of the
run.

**Mismatch.** Reported at full size as a limit, in the main text. The measured
rate is published alongside the published sector rate with the discrepancy
stated in full (factor, interval, direction); if the cause is attribution
(tunnel settlement) or an invalid run, that is stated. A mismatch is never
relabelled as a pass, and the run is never re-dispatched under changed
thresholds to make it one (§9).

In all three outcomes the run id, the pinned science revision, the release
(P05023), the window, the AOI WKT and the policy version are recorded in
Supplement §S12, and the data file is placed on the flagged-areas page only
after the acceptance checks in §7 are satisfied.

## 9. No-tuning rule

No tuning on Brienz is permitted. The policy, gates, window, AOI, target box,
comparison rates and tolerance in this protocol are frozen at version 1.0
(2026-12-05). No threshold, gate, window, AOI, target-box or policy change
may be made on the basis of the Brienz result — before, during or after the
run. If a follow-up run is wanted (different window, different policy, a
re-drawn AOI), it requires a new protocol version with a new date, a stated
reason, and a fresh pre-registration before dispatch; the version-1.0 result
stands as recorded and is not overwritten. Any change to this document after
dispatch is a new version, never a silent edit; the change log below records
every version.

**Change log**

| Version | Date | Change |
| --- | --- | --- |
| 1.0 | 2026-12-05 | Frozen pre-registration. No run dispatched. |

## 10. Pre-dispatch checklist (owner approval required)

1. Owner approves this protocol (version 1.0) and the dispatch.
2. Confirm the policy file is unchanged since the round-13 freeze (v2.0,
   12-pixel minimum) and record its hash in the run record.
3. Confirm the pinned science revision at dispatch time; record it; note any
   move since FD-24's `006d4cd1485cf80e509eaf8717c12e9c6390ac09` in the run
   record and in §S12.
4. Insert the `displacement_jobs` record as `queued`, flip to `dispatching`
   BEFORE dispatching.
5. Dispatch via the API endpoint with the §4 inputs, exactly as written.
6. On completion, run the §7 acceptance checks before the result is quoted
   anywhere — including in the paper, the dashboard, or any message.
