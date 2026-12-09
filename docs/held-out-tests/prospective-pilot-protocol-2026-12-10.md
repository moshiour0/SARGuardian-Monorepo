# Prospective pilot — pre-registration protocol

**Protocol version:** 1.0 — frozen 2026-12-10
**Status:** PRE-REGISTRATION. No pilot run has been dispatched, no screen has
been run on new acquisitions, and no results exist. This document is written
before any pilot run and must be committed unchanged before the first dispatch.
**Companion documents:** the Brienz pre-registration protocol v1.0
(`docs/held-out-tests/brienz-prereg-protocol-2026-12-05.md`, frozen 2026-12-05)
and its research note; the Master Validation benchmark scorecard
(manuscript Table 7 / SI §S27.1); the Master Validation prompt Part 5
(experimental design) and Part 5.4 (benchmark metric table).
**Language:** en-GB.

## 0. What this pilot is, and what it is not

**Question.** Does the SARGuardian screen, under the frozen policy v2.0, flag
genuinely new movement on *new acquisitions* — acquired after this protocol
is frozen — over known hazard polygons, and can a flag be delivered to a human
reviewer in time for the delivery time to be measured?

**Why a pilot, not another replay.** Every run in the Master Validation
(FD-23–FD-28, T-7, Brienz FD-26, held-out B-series) was dispatched *after* its
event, on pre-event acquisitions. Their observation leads (+6.13 d, +12.39 d,
+14.29 d) are replay gaps, not warning leads. The data-availability lead is
Unavailable for every run (no per-granule publication timestamp was retained)
and the review lead is Unavailable for every run (no flag was ever delivered
to a reviewer). No retrospective replay can close those two gaps. Only a
prospective run — frozen first, dispatched on new acquisitions, with a
notification path and retained timestamps — can measure them. That is H5
(operational warning), currently Not demonstrated, and H4 (retrospective
pre-event screening), currently Partially demonstrated: this pilot is the
first step toward testing either honestly.

**What the pilot will NOT claim.** A flag on new acquisitions is a
prospective detection, not a collapse prediction. A null (no flag) on a site
whose published rate sits below the detection floor is the expected outcome,
not a failure. If no event occurs during the pilot, no review lead time can be
measured — that is reported as "no event occurred during the pilot window",
never as a lead time. A retrospective replay is never relabelled as a
prospective result (MD Part 15, rule 3).

## 1. Frozen policy v2.0 (exact gates — same as Brienz protocol v1.0 §3)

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
pixels. v1.0 stays frozen. No gate may be changed for any pilot run.

Stage 2 analyses movement and velocity only inside the flagged polygon, with
uncertainty mandatory. Method (contract v1.1 — the contract of the FD-23
acceptance re-run, FD-27 and FD-28; the multi-ring fix is included): GOFF,
per-pair relative median inside the flagged polygon minus AOI background,
divided by span; pooled inverse-variance rate with 95% intervals. GUNW
velocity is withheld throughout (as in every audited run).

**Product release — a pre-registered change from the audited runs.** The
audited runs used PROVISIONAL P05023 products. The pilot uses **VALIDATED**
products (P05036; VALIDATED L-band release 6 November 2026, products from
acquisitions beginning 21 October 2026, per the NASA NISAR page cited in MD
Part 5.3). Do not mix product versions without quantifying their effects (MD
Part 5.3): the first pilot cycle therefore includes a floor re-check (§7.4)
before any event-site score is reported — the frozen policy is run over a
stable control on the new VALIDATED pairs and the null rate is compared with
the retrospective 0.0153/km² bound. If the re-check fails, the pilot stops and
the version effect is diagnosed before any further dispatch.

**Science revision.** The pinned science revision at dispatch time is recorded
in each pilot run record. The current pin is
`006d4cd1485cf80e509eaf8717c12e9c6390ac09`. Do NOT silently replace a pinned
revision — if the pin has moved, note the change in the run record and in the
paper's §S12 mapping.

**Dispatcher.** Workflow `.github/workflows/sarguardian-aoi-wkt-dashboard.yml`
(the FD dispatcher; do NOT use `sarguardian-aoi-wkt-dispatcher.yml`), via the
API dispatch endpoint with `GITHUB_ACTIONS_TOKEN` from Vercel (project
sar-guardian-monorepo-api, Production environment). No new secrets. Each pilot
run takes the next free FD number at dispatch time (FD-29 onwards); do not fix
numbers here. Record each dispatch in `displacement_jobs` first (INSERT as
`queued`, flip to `dispatching` BEFORE dispatching), as for FD-23/24/25.

## 2. Pilot sites and frozen geometries

Four monitoring arms (P-A to P-D) plus two stable-ground controls (C-P1, C-P2).
Geometries are frozen here and must be dispatched exactly as written. Every
WKT below was copied verbatim from its source file by script (builder:
`build_prospective_pilot_protocol_2026_12_10.py` in the workstream record);
no WKT was typed from memory. Areas were recomputed from the WKTs: FD-23
954.69 km² (UTM45N) vs 956.4 km² recorded (1.71 km², 0.18% — UTM vs geodesic
area); FD-28 11.6666 km² exact; Spitze 0.4511 km² exact; Brienz AOI 65.45 km²
vs 65.32 km² recorded (0.13 km², 0.2%); Brienz target 12.75 km² vs 12.72 km²
recorded (0.03 km², 0.2%). The residuals are projection, not different
polygons.

### P-A. Brienz/Brinzauls, Switzerland — blind-geometry arm

**AOI WKT** (rectangle, lon/lat order, closed ring; from Brienz protocol v1.0
§2; recomputed area 65.45 km² UTM32N vs recorded 65.32 km²):

```
POLYGON ((9.54 46.64, 9.65 46.64, 9.65 46.71, 9.54 46.71, 9.54 46.64))
```

**Target box WKT** (the pre-registered "known moving slope"; area 12.75 km²
UTM32N vs recorded 12.72 km²; the authors' construction from the verified
anchors and the published DSGSD scale — NOT a published outline):

```
POLYGON ((9.57 46.665, 9.62 46.665, 9.62 46.695, 9.57 46.695, 9.57 46.665))
```

**Ground truth (independent, published, dated during the pilot window).**
*Informationsbulletin zum Brienzer Rutsch* (Gemeinde Albula/Alvra), the
bulletins published during the pilot window; method GNSS + robotic total
station + permanent ground-based SAR network (Manconi et al. 2024). Frozen
comparison rates at freeze time (bulletin 135, 14 August 2026): upper debris
slope ca. 1.0 m/yr (2.74 mm/day), plateau ca. 0.9 m/yr, west ca. 0.6 m/yr,
Caltgeras ca. 0.15 m/yr, village < 0.05 m/yr — all "ca." values with no
published uncertainty. The comparison value for any flagged polygon is the
published rate of the sector that polygon overlaps (fastest overlapped sector
where several overlap). **Pre-registered prediction: a null is expected** at
these rates (fastest 2.74 mm/day is 3.4× below the 9.2 mm/day window floor;
a 12-day pair accumulates 0.033 m, 7.6× below the 0.25 m gate; the
demonstrated detection limit is 50 mm/day at 0.5 km²). A flag here would
therefore require a real acceleration above anything in the 2026 bulletins —
which is exactly what a prospective pilot is for. **Blindness note:** the AOI
and target box were frozen 2026-12-05, before any pilot acquisition and
before any future event; no pilot geometry uses knowledge of a future event.
The target box is the authors' construction, stated as such.

### P-B. Spitze Stei, above Oeschinensee, Kandersteg, Switzerland — blind-geometry arm

**AOI WKT** (the FD-25 flagging AOI, 13.62 km²; recomputed 13.62 km²):

```
POLYGON((7.70 46.47, 7.74 46.47, 7.74 46.51, 7.70 46.51, 7.70 46.47))
```

**Target polygon WKT** (the "Rutschung Spitze Stei" outline, 44 vertices,
0.4511 km²; digitised from the municipality of Kandersteg's published
Swisstopo-based map, georeferenced on the map's own LV95 1-km grid; centroid
7.719955 E, 46.482682 N; cross-checked against the published ~0.5 km² area,
the 2,200–2,900 m elevation band and the NW dip — see
`spitze-stei-run-spec.md` §1):

```
POLYGON ((7.722734 46.486471, 7.722088 46.486264, 7.721658 46.486384, 7.720578 46.485435, 7.719975 46.485318, 7.720145 46.484931, 7.720012 46.484188, 7.719321 46.483684, 7.717858 46.483658, 7.717385 46.483748, 7.717257 46.483927, 7.716827 46.483928, 7.716528 46.484494, 7.715756 46.484971, 7.715237 46.484408, 7.714806 46.48423, 7.713864 46.485006, 7.71296 46.484948, 7.712789 46.485127, 7.711627 46.48513, 7.712056 46.484861, 7.712354 46.484325, 7.712784 46.484146, 7.712909 46.483343, 7.713465 46.482747, 7.715266 46.481493, 7.716124 46.481075, 7.717375 46.481815, 7.717633 46.481815, 7.719169 46.479253, 7.720156 46.478864, 7.721491 46.47901, 7.722006 46.47883, 7.722738 46.478977, 7.723604 46.480105, 7.723781 46.480967, 7.724818 46.481945, 7.724994 46.482659, 7.725512 46.482955, 7.725431 46.483936, 7.724787 46.484235, 7.724704 46.484771, 7.723849 46.485814, 7.722734 46.486471))
```

**Ground truth (independent, published).** Municipality of Kandersteg
*Rutschungsperimeter* map (published, Swisstopo-based); Geotest monitoring
(GPS, radar, drones; slope monitored since 2018; sensors recorded up to
70 cm movement in a day; permanent exclusion zone since November 2019);
published event record (the 8 August 2026 ~1,500 m³ rockfall and the 11 August
debris flow) as the retrospective anchor only. Prospective ground truth is
the municipal monitoring record and bulletins published during the pilot
window, plus Sentinel-2 optical change (10 m) for any large surface change.
**Pre-registered prediction: a null is expected** at the retrospectively
measured rates (Known Place reference-dependent 14.7 / 14.0 / 29.0 mm/day;
directly measured motion about 5–15 mm/day sits at or below the 13–32 mm/day
floors; the robust-z gate was binding in every usable FD-25 pair). The pilot
tests whether continued monitoring on new acquisitions changes that — and
whether a future acceleration crosses the floor. **Blindness note:** the
target comes from an independent published map, not from SARGuardian outputs;
the AOI and target were frozen before any pilot acquisition.

### P-C. Langtang Lirung, Nepal — monitoring arm (NOT blind)

**AOI WKT** (the FD-23 AOI; recomputed area 954.69 km² UTM45N vs scorecard
956.4 km² geodesic — the 0.18% difference is projection, not a different
polygon; source file
`apps/web/src/data/langtangRun46733755242FlaggedAreas.json`, field `aoi_wkt`):

```
POLYGON ((85.389753999999996 28.359010999999999, 85.204359999999994 28.188479000000001, 85.402113999999997 28.081909, 85.731703999999993 28.189689000000001, 85.690505000000002 28.296151999999999, 85.389753999999996 28.359010999999999))
```

**Ground truth (independent).** ITS_LIVE Sentinel-1 annual velocity
composites (background 85 mm/day median at C009); Sentinel-2 feature
tracking (paper's own S2 result 275 ± 24 mm/day at 284° vs NISAR 206 at
285°); RGI glacier outlines (C009 lies 100% inside RGI2000-v7.0-G-15-05732).
Event ground truth, if a new collapse occurs during the pilot, is the
published record (Sah, Carlà, Meena and contemporaneous reporting), dated
after the flag delivery. **Pre-registered prediction:** continued fast motion
on glacier ice (C009 ~206 mm/day, four-reference range 204.1–208.0) is
expected to keep flagging; the scored question is whether the flag set on new
acquisitions still contains the independently tracked fast-ice polygon, and
at what review lead a flag would be delivered before any new event.
**Blindness note (stated plainly):** this arm is NOT a blind-discovery test.
The FD-23 AOI's pre-event selection is unverified (no timestamped pre-event
record survives; the assertion was removed from the manuscript), and the AOI
is known to contain the fast-moving glacier. Its prospective value is
continued-motion scoring and lead-time measurement, not discovery. Any
claim about this arm must carry that label.

### P-D. Budhi Gandaki corrected area, Nepal — monitoring arm (NOT blind)

**AOI WKT** (the FD-28 corrected AOI, 11.6666 km²; from
`manifests/runs-fd23-fd28-t7.json`, FD-28 `aoi_wkt`):

```
POLYGON ((84.9196 28.5174, 84.9544 28.5174, 84.9544 28.5483, 84.9196 28.5483, 84.9196 28.5174))
```

**Ground truth (independent, published).** Sah (2026d) Budhi Gandaki source
and release (EarthArXiv preprint, version 2, 30 October 2026,
doi:10.31223/X5QJ8G); the author-reconstructed release union used for FD-28
scoring (90.4% of the FD-28 flag inside the union; 0 overlap with rock Face
B); Sentinel-2 optical record of the pinned slope. **Pre-registered
prediction:** the FD-28 flag was a single polygon on glacier ice (home rate
243.1 mm/day [233.1, 253.1], A098, 4 pairs); continued motion on the ice is
expected to keep flagging in this small AOI, and the scored question is the
same as P-C. **Blindness note (stated plainly):** this arm is NOT a
blind-discovery test. The FD-28 AOI was drawn post-hoc from the known source
location (that is why FD-24's AOI missed it). Re-using it prospectively
monitors a known source area; it cannot demonstrate blind discovery, and no
claim about this arm may say otherwise.

### C-P1, C-P2. Stable-ground controls (new units, never dispatched)

Two new control units from the held-out strata design
(`evidence/heldout_strata.json`, SHA-256
`47ec658e6df15419a8274bcf0bb5bd937509a7674ac401f4bdb9ec40e7ca6344`),
selected by a pre-stated rule, not by inspection of results: the first
components in file order in each stratum that were NOT used by any B-series
or early held-out unit.

| Unit | Stratum | Component index | Area | Centroid | Selection basis |
|---|---|---|---|---|---|
| C-P1 | H1 steep exposed bedrock | [1] | 23.8 km² | 85.25719 E, 28.19035 N | Not a source of any B-unit (B1–B4 = H1-0 frags 1–4; B5 = H1-2; B6 = H1-3; B7 = H1-4; B8 = H1-5; B9 = H1-rank6) and not an early unit (H1 run #33, H2-0 run #34, H2-2 run #35) |
| C-P2 | H2 steep glacier margin | [1] | 26.53 km² | 85.50391 E, 28.25594 N | Same rule; H2-0 and H2-2 were already screened (runs #34, #35); H2-1 was not |

The component WKTs have 950 (C-P1) and 1,126 (C-P2) vertices; they are NOT
pasted into this document, because a pasted long polygon is exactly how the
2026-12-08 B9 dispatch error happened (a polygon written from memory; stopped
before submitting). Instead the WKTs are frozen by (source file + SHA-256 +
component index + centroid + area) and the dispatcher extracts them verbatim
by script from `heldout_strata.json`, recording the extracted WKT's SHA-256
in the run record. **Pre-dispatch gate:** compute the overlap of each control
against every B-unit and early-unit geometry; the overlap must be 0 — if it
is not 0, the unit is not dispatched and the protocol is amended by a new
version, not silently edited.
**Pre-registered prediction:** 0 flags on both controls (the pooled
retrospective bound is 0.0153 flags/km² on 196.0511 km²; the 0.05/km²
falsifier from the B-series design applies per unit). Any flag is reported at
full size with its location, rate and gate values — a control flag is a
false-flag measurement, not a result to hide. **Double-count rule:** C-P1/C-P2
sit inside the FD-23 AOI, so they are also screened by the P-C cycles. A flag
inside a control is counted once, in the control arm; the P-C flag count is
reported both gross and net-of-controls.

## 3. New-acquisition schedule (what gates each step)

**Acquisition facts (verified 2026-12-10).** NISAR L-band: 12-day exact repeat
per track; ascending + descending passes give ~6-day average sampling
globally; five overlapping tracks over central Nepal give a pass roughly every
2 days (NASA mission overview, https://science.nasa.gov/mission/nisar/ —
"observe Earth's land and ice-covered surfaces globally with 12-day
regularity on ascending and descending passes, sampling Earth on average
every 6 days"). ASF DAAC nominal product latency 36–72 h (the value used in
the Master Validation lead-time table). A 12-day GOFF pair needs two
acquisitions on the same track; the screen needs ≥ 2 pairs for the persistence
gate, so a scorable cycle needs at least two completed pairs on at least one
track (more tracks are better; the pre-defined track rule is §5: all tracks
with valid pairs — no favourable-track selection).

| Step | Earliest feasible date | Gate |
|---|---|---|
| Protocol frozen (this document, v1.0) | **2026-12-10** | Draft PR opened (not merged — the coordinator sequences merges); no pilot dispatch before the freeze commit. |
| Reviewer panel appointed (owner decision, §4) | Owner's timing | No flag may be delivered until at least one reviewer has consented. Cycles may still run and be scored as "flag recorded, no reviewer appointed" — but then no review lead exists, and that is stated, not hidden. |
| Cycle 1 dispatch (all arms) | **Late December 2026** (first 12-day pair completing after the freeze + 36–72 h ASF latency + run + 24 h notification) | ≥ 1 completed 12-day pair per site on ≥ 1 track, products published in the ASF catalogue with publication timestamps retained (§6); VALIDATED release; floor re-check (§7.4) passes. The exact date is set by the ASF catalogue check at dispatch, not by this protocol — do not dispatch on a calendar date if the catalogue check fails. |
| Cycle 1 flag delivery | Within 24 h of the Cycle 1 run completing | §4 notification path executed with timestamps. |
| Monthly cycles | Every ~12 days per track thereafter (effective ~2-day sampling over Nepal; ~6-day average sampling over Switzerland) | Same gates as Cycle 1, each cycle. |
| Interim scoring | After each cycle (§7) | Scores are recorded per cycle; no threshold, gate, window, AOI or policy change may be made on the basis of any interim score (§8). |
| Pilot verdict (scored result) | **Not before ~2027-06-10** (6 months of cycles) | ≥ 6 monthly cycles run (or ≥ 12 cycles counting both pass directions); every flag delivered within 24 h with timestamps; benchmark table (§7) complete for every cycle; review lead reported as measured, or as "no event occurred during the pilot window". A single cycle is a feasibility check, not a verdict. |

**What gates each step, in one line:** the ASF catalogue (acquisitions exist,
are published, and their publication times are retained); the VALIDATED
release; the floor re-check; the reviewer panel's consent; and the calendar
— none of them can be hurried by re-dating the protocol.

## 4. Notification path (so a review lead time can be measured)

**Current state (honest).** The human-review workflow (D6 evidence dossier,
D7 review record) is proposed, not implemented. The deployed dashboard cannot
screen. There is no automated reviewer notification anywhere in the system.
This pilot therefore uses a **manual notification path** until D6/D7 land,
and says so:

1. Within **24 hours** of a pilot run completing, the operator assembles the
   flag dossier for every flagged polygon: `candidates.geojson`,
   `stage2-result.json` (per-pair rates, intervals, home series), the
   AOI/target overlay figure, and the run record (run id, window, release,
   policy, science revision).
2. The dossier is sent **by email** to each consenting reviewer on the panel
   (§4.1) AND recorded on the SARGuardian dashboard flagged-areas page AND
   in the `displacement_jobs` record, with three timestamps each:
   run-completed (UTC), dossier-sent (UTC), reviewer-receipt (UTC, from the
   email record / reviewer acknowledgement).
3. The reviewer is asked for one thing: an acknowledgement of receipt with
   the time they read it, and a yes/no on whether the flag looks like a
   slope-motion candidate worth field follow-up. That acknowledgement is the
   evidence that a human could have acted. No reviewer is asked to predict a
   collapse.
4. If a run flags nothing, no email is sent — but the null is recorded with
   the same run record and the cycle's gate diagnosis (§7.5), so null cycles
   are evidence, not gaps.

### 4.1 Reviewer panel — OWNER DECISION NEEDED

**No reviewer is named in this protocol.** The four verified reviewer contacts
from the paper's outreach work (Ajay Kumar Sah, Tommaso Carlà, Priyom Roy,
Sansar Raj Meena — public emails verified 2026-12-06) are *candidates for
invitation*, not appointed reviewers. Inviting them as pilot reviewers is a
different ask from the drafted outreach emails (which ask one scientific
question each); it needs their consent, and the Carlà outreach email itself
is still unsent (Gmail not connected). **The single decision the owner must
make:** appoint the pilot reviewer panel (who, and for which sites) and
approve the invitation wording — or run the pilot with cycles scored but no
reviewer deliveries until a panel exists. Until at least one reviewer
consents, every flag is recorded as "flag recorded, no reviewer appointed"
and no review lead exists.

## 5. Leakage controls (MD Part 5.2 — mandatory)

| MD 5.2 rule | How this pilot complies |
|---|---|
| Do not select/redraw AOIs using the final known source location and then claim blind discovery | P-A/P-B geometries were frozen before any pilot acquisition; P-C/P-D are labelled monitoring arms (NOT blind) in §2, with the reason stated. No AOI is redrawn during the pilot. |
| Do not use a post-event product in a pre-event evaluation | Each cycle's window uses only acquisitions published before the cycle's scoring date; any event that occurs mid-cycle splits the cycle — pairs spanning the event are excluded from the pre-event score and reported separately. |
| Do not use future observations to create an earlier flag | Flags are created only from acquisitions available at dispatch; the dispatch timestamp and the ASF publication timestamps are recorded (§6). |
| Do not tune thresholds after looking at held-out event results | §8 no-tuning rule: no gate, threshold, window, AOI, target-box or policy change on the basis of any pilot result. A follow-up needs a new protocol version. |
| Do not change ranking weights to make an event appear in the top positions | No ranking exists in the code; recall is scored under the system's size order only (§7.2). The post-hoc home-rate order is not a system result and is never scored as one. |
| Do not select only favourable tracks/granules without a pre-defined rule | Pre-defined track rule: all tracks with valid pairs are used; the run's product list is recorded after dispatch, not chosen before it. |
| Do not remove difficult or failed runs from the final results | Every dispatched run is reported — completed, failed, invalid polygons, home mismatches — with its run id. A failed run is diagnosed before any re-dispatch, exactly as for FD-24. |
| Separate development / calibration / held-out / independent-external sets | Development = FD-23–FD-28 (retrospective, frozen). Calibration = not part of this pilot (P1 roadmap item, separate protocol). Held-out = the pilot cycles themselves (frozen before dispatch). Independent external = the ground-truth sources in §2, which SARGuardian does not produce. |
| Small sample size stated | The pilot has 4 monitoring arms + 2 controls and, at most, a handful of events in 6 months. All rates carry intervals; no generalisation beyond the tested sites is claimed. |

## 6. Data-availability replay (MD Part 5.3) — fixing the retrospective gap

For every pilot cycle, reconstruct the information that was available on each
historical date, using only products acquired before the cutoff, actually
available in the public catalogue before the cutoff, and generated with the
declared release (VALIDATED P05036). **The retrospective gap is fixed by
retention:** for every granule used, record the ASF catalogue publication
timestamp at dispatch (the missing field that made the data-availability lead
Unavailable for every retrospective run). For each cycle and each site,
compute and record separately:

- **Observation lead time** = event time − latest eligible pre-event
  acquisition time. (Only defined if an event occurs.)
- **Data-availability lead time** = event time − actual product publication
  time. (Only defined if an event occurs; requires the retained timestamps.)
- **Processing lead time** = event time − candidate flag creation time.
  (Flag creation time = run completion time in the run record.)
- **Review lead time** = event time − actual reviewer receipt/availability
  time. (Only defined if a flag was delivered to a reviewer before the
  event; this is the only quantity that establishes a human reviewer could
  have had time to act, and only when actual notification evidence exists.)

If the system is executed after an event, that cycle is reported as a
retrospective replay, not a prospective warning demonstration. If no event
occurs in a cycle, all four leads are "not applicable (no event)", not
estimated.

## 7. Scoring rules (MD Part 5.4 benchmark metric table)

Every cycle is scored on the same 18-metric table, per site, with each metric
labelled Measured / Derived / Estimated / Unavailable / Not meaningful — the
same status scheme as the Master Validation scorecard (manuscript Table 7).
Recall uses the system's own size order; the post-hoc home-rate order is not
a system result and is reported separately, never as the score.

### 7.1 Metric table (per cycle, per site)

| # | Metric | Meaning | Status rule |
|---|---|---|---|
| 1 | Eligible product count | Products genuinely available before the cycle cutoff | Measured (ASF catalogue at dispatch) |
| 2 | Temporal support | Independent valid temporal pairs | Measured |
| 3 | Source-area coverage | Fraction of the independently mapped source/target with valid observations | Measured where the target exists (P-A target box, P-B target polygon); Derived elsewhere; Unavailable if no per-source valid-pixel count is retained |
| 4 | Detection outcome | Whether any qualifying candidate intersects the source/target | Measured |
| 5 | Candidate count | Number of flags produced | Measured |
| 6 | Source overlap | Intersection-over-Union and source coverage | Derived (geometry) |
| 7 | Distance to source | Candidate-centroid distance with spatial uncertainty | Derived |
| 8 | Top-1 source recall | Whether the best-ranked candidate includes the source | Measured (system size order) |
| 9 | Top-3 source recall | Whether a source-associated candidate appears in the top three | Measured (system size order) |
| 10 | Top-5 source recall | Whether a source-associated candidate appears in the top five | Measured (system size order) |
| 11 | Ranking quality | Rank-based metric, where ground truth supports it | Not implemented (no ranking exists in code) — report as such, do not substitute the post-hoc home-rate order |
| 12 | Candidate burden | Number of candidates requiring review | Measured (count) + Derived (per km²) |
| 13 | False flags | Independently assessed non-relevant candidates | Measured only where independent ground truth rules a flag out; otherwise Unavailable (a flag elsewhere in the AOI is measured motion, not proven false) |
| 14 | False-flag density | False candidates per observable km² and/or observation period | Derived from metric 13 where defined; control-based bound otherwise (pooled 0.0153/km² retrospective bound; 0.05/km² falsifier) |
| 15 | Observation lead time | Acquisition-based time difference | Measured if an event occurs; Not applicable otherwise |
| 16 | Availability lead time | Actual product-publication-based time difference | Measured if an event occurs AND publication timestamps were retained; Unavailable otherwise (do not estimate) |
| 17 | Processing latency | End-to-end processing duration | Measured (run wall time) |
| 18 | Evidence quality | Uncertainty, pair support, independent-track confirmation | Derived (judgement with stated reasons) |

Do not calculate metrics for which there is no defensible ground truth.
Clearly state which metrics are Measured, Derived, Estimated, Unavailable or
Not meaningful for the current sample — in every cycle's score row.

### 7.2 Recall and hit definitions (frozen)

- **P-A (Brienz):** a hit is a flagged polygon intersecting the target box
  (§2). A flag adjacent to (but not overlapping) the box is reported with
  distances and is neither a hit nor a miss by itself; the box is not redrawn.
- **P-B (Spitze Stei):** a hit is a flagged polygon intersecting the target
  polygon (0.4511 km²). The permanent exclusion zone is the runout area, NOT
  the target — a flag in the exclusion zone but outside the target is not a
  hit.
- **P-C (Langtang):** a hit is a flagged polygon containing or intersecting
  the independently tracked fast-ice area (ITS_LIVE velocity above the local
  background, or the Sentinel-2 feature-tracking fast polygon). The Meena
  detachment point (85.52985 E, 28.29041 N) is a point check, not the hit
  definition — the 2026 detachment has already happened.
- **P-D (Budhi):** a hit is a flagged polygon intersecting the Sah release
  union (author-reconstructed, area-equivalent-circle proxy — stated as such).
  A flag on Face B (rock) is scored separately from a flag in the union.
- **Controls:** any flag is a false flag for the control arm (metric 13/14),
  reported at full size.

### 7.3 Acceptance criteria (per cycle, per site — stated before any run)

**PASS (detection).** All of: (a) Stage 1 flags at least one polygon
overlapping the site's target/hit area; (b) Stage 2 measures it with a pooled
rate inside the factor-of-2 tolerance of the published/independent rate for
that area (tolerance factor 2, as in Brienz v1.0 §7 — the published values are
"ca." values with no published uncertainty); (c) the measured direction is
consistent with the independent direction (southward component at Brienz;
down-slope NW at Spitze Stei; ~285° at Langtang C009; ENE at the Budhi pinned
slope where applicable); (d) the run status is `COMPLETED` with 0 invalid
polygons and 0 home mismatches; (e) the flag was delivered to a reviewer
within 24 h (for the review-lead arm — a pass without delivery is a detection
pass but not a warning pass, and is labelled as such).

**NULL (expected at Brienz and Spitze Stei at current rates).** No flagged
polygon overlaps the target, and the run status is `COMPLETED` with 0 invalid
polygons and 0 home mismatches. A null must be accompanied by the gate
diagnosis: for the target, report maximum robust z, maximum displacement and
persistence, so the paper can state *how far* below the gates the signal sits.
If the run outputs do not carry the per-pixel diagnostics, state that
explicitly instead of substituting an estimate. Flags elsewhere in the AOI, if
any, are counted and reported individually against the placebo expectation
(0.012 flags/km², 95% CI [0.0014, 0.043] — measured on gentle, low, ice-free
ground and therefore indicative only for steep alpine AOIs).

**MISMATCH.** Any of: (a) a flagged polygon overlaps the target but its
Stage-2 pooled rate lies outside the factor-of-2 tolerance; (b) it overlaps
but its measured direction is inconsistent with the independent direction;
(c) it overlaps but the displacement is attributable to a different process
(e.g. Brienz drainage-tunnel construction settlement — up to about 15 cm in
the meadows toward Vazerol — is reported as an attribution mismatch, not a
pass); (d) the run status is not `COMPLETED`, or polygons are invalid or
home-mismatched — in which case the run is not accepted at all and the failure
is diagnosed before any re-dispatch.

**What does not count.** A flag adjacent to (but not overlapping) the target
is neither a pass nor a null by itself. A single-pair transient fails the
persistence gate by construction and is not a pass. No threshold, gate,
window, AOI, target-box or policy change may be made on the basis of the
result (§8).

### 7.4 First-cycle floor re-check (VALIDATED-release gate)

Before any event-site score is reported from Cycle 1: run the frozen policy
on the new VALIDATED pairs over the two control units (C-P1, C-P2) and confirm
the null rate is consistent with the retrospective pooled bound (0.0153/km²).
If either control flags, the cycle is reported as a floor re-check failure,
the VALIDATED-vs-PROVISIONAL version effect is diagnosed (pair-by-pair
comparison on the same acquisitions where both releases exist), and no
event-site score is published until the diagnosis lands. This re-check is
itself a pre-registered outcome, not a post-hoc excuse.

### 7.5 What each cycle's record contains

Run id, FD number, pinned science revision, release (VALIDATED P05036),
window, AOI WKT, policy version, product list with ASF publication
timestamps, `stage2-result.json`, `candidates.geojson`, the 18-metric score
row (§7.1), the gate diagnosis for the target, the notification timestamps
(§4) or "no reviewer appointed", and the cycle verdict (PASS / NULL /
MISMATCH per §7.3). Every cycle's record is committed to the repository and
appended to the pilot log; nothing is reported only in chat.

## 8. No-tuning rule

No tuning on pilot data is permitted. The policy, gates, windows, AOIs,
target boxes, comparison rates and tolerances in this protocol are frozen at
version 1.0 (2026-12-10). No threshold, gate, window, AOI, target-box or
policy change may be made on the basis of any pilot result — before, during
or after any run. If a follow-up run is wanted (different window, different
policy, a re-drawn AOI), it requires a new protocol version with a new date,
a stated reason, and a fresh pre-registration before dispatch; the version-1.0
result stands as recorded and is not overwritten. Any change to this document
after the first dispatch is a new version, never a silent edit; the change log
below records every version.

**Change log**

| Version | Date | Change |
| --- | --- | --- |
| 1.0 | 2026-12-10 | Frozen pre-registration. No pilot run dispatched. |

## 9. Pre-dispatch checklist (owner approval required)

1. Owner approves this protocol (version 1.0) and the pilot.
2. Owner appoints the reviewer panel (§4.1) or explicitly approves running
   cycles with "no reviewer appointed" recorded.
3. Confirm the policy file is unchanged since the v2.0 freeze (12-pixel
   minimum) and record its hash in the run record.
4. Confirm the pinned science revision at dispatch time; record it; note any
   move since `006d4cd1485cf80e509eaf8717c12e9c6390ac09` in the run record and
   in §S12.
5. Confirm the release is VALIDATED (P05036) for the cycle's acquisitions;
   record the ASF publication timestamp for every granule used.
6. For C-P1/C-P2: extract the WKTs verbatim by script from
   `heldout_strata.json` (SHA-256
   `47ec658e6df15419a8274bcf0bb5bd937509a7674ac401f4bdb9ec40e7ca6344`),
   record the extracted WKTs' SHA-256 values, and verify 0 overlap with every
   B-unit and early-unit geometry before dispatch.
7. Insert the `displacement_jobs` record as `queued`, flip to `dispatching`
   BEFORE dispatching.
8. Dispatch via the API endpoint with the frozen inputs, exactly as written.
9. On completion, run the §7 acceptance checks and the §7.4 floor re-check
   (Cycle 1) before the result is quoted anywhere — including in the paper,
   the dashboard, or any message.
10. Deliver any flag within 24 h via §4 and record all three timestamps.

## 10. Honest timeline (summary)

- **2026-12-10:** protocol v1.0 frozen (this document). Nothing has run.
- **Late December 2026:** earliest Cycle 1 flags (gated on the ASF catalogue,
  VALIDATED release, floor re-check and reviewer consent — not on the calendar).
- **2027-01 to 2027-06:** monthly cycles; interim scores recorded per cycle,
  no tuning, no verdict.
- **~2027-06-10 at the earliest:** first scored pilot verdict (≥ 6 months of
  cycles). A review lead time is measurable only if an event occurs after a
  flag delivery during the pilot; if no event occurs, the pilot yields
  detection/null scores and a false-flag density — which is a result, not a
  failure — and the review lead stays Unavailable, honestly.
- **After the verdict:** the pilot result is written into the paper (§7.8
  scorecard, §10.3 H4/H5 verdicts, §12 roadmap) only from the committed cycle
  records, never from chat summaries.

---
*Protocol v1.0, frozen 2026-12-10. Prepared by workstream F (P0 submission
prep + prospective pilot protocol) of the SARGuardian master-validation
roadmap execution. Author: Moshiour Rahman Sarker (moshiour0). No pilot run
has been dispatched under this protocol. This is a pre-registration record,
not a result.*
