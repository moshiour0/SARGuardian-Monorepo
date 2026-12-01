# P2 reproducibility record — Langtang analysis

A checkable record of the pipeline state as it stood on 2026-12-01, so an
independent reader can reproduce it. Pins were verified live on that date
from `origin/main`. Re-verify live values (deployments, job counts, cutover
status) at submission; they change.

## Pins

| Item | Pin |
|---|---|
| Repository | `moshiour0/SARGuardian-Monorepo` |
| Main commit | `9c90820943abd2941fe6ff96266dfd410260ec01` (PR #18 merge) |
| Science revision (single, promoted) | `006d4cd1485cf80e509eaf8717c12e9c6390ac09` (PR #15) |
| Source pins | `docs/migration/source-pins.json`: nisar_science `006d4cd…`, dynamic `dd64b7ad…`, backend `97d84945…` |
| Dashboard workflow | `.github/workflows/sarguardian-aoi-wkt-dashboard.yml`, blob `3c8f0ff2` |
| Live-validation workflow | `.github/workflows/sarguardian-live-validation.yml`, blob `2c0966b5`; `SCIENCE_SOURCE_COMMIT: 006d4cd…` |
| Flagging policy | `docs/policies/flagging-policy-v1.0.json`, blob `121c5ceb`; v1.0 FROZEN, `UNCALIBRATED_EXPLORATORY` |
| Stage 2 implementation | `engines/find-displacements/stage2/stage2_flagged_velocity.py`, blob `4d586e89` |
| Production API | Vercel deployment `dpl_Gwz14NrBRiG1qjFUhhQ9RsgpTH8M`, READY, on `9c908209`; `/health` HTTP 200 |
| Production web | Vercel deployment `dpl_BPA1p6G1n8hJg6ubeugYbkUnRGcg`, READY, on `9c908209` |
| Supabase project | `qbmhpdprvxssqinnommz` (Tokyo, Postgres 17.11.0.018) |
| Langtang job | `public.displacement_jobs`, `3cb81f99-f23c-434f-973d-3706a56ff776` — Langtang, Gosaikunda-04, 2026-06-20 to 2026-08-23, succeeded, 12 GOFF + 11 GUNW |

## Checkout

```bash
git clone https://github.com/moshiour0/SARGuardian-Monorepo.git
cd SARGuardian-Monorepo
git checkout 9c90820943abd2941fe6ff96266dfd410260ec01
git rev-parse HEAD   # must print the commit above
```

## Environment

Python 3.12.3. The science suite runs from `science/nisar-core/` with its
pinned `requirements.txt`. Figure and document builds need `matplotlib`,
`numpy` and `python-docx` (system `python3` in the P2 runs had `python-docx`;
the figure virtual environment had `matplotlib` + `numpy`).

## Commands and observed outputs (2026-12-01)

Science suite, from `science/nisar-core/`:

```bash
python -m pytest tests/ -q
# 339 passed, 32 warnings in 19.42s
```

Headline bound — the NISAR floors, no products needed, from
`science/nisar-core/`:

```bash
python src/bound.py
```

Recomputes the headline table from the committed CSVs in under a second.
Observed: candidate 4 (5,370 m, published) — LOS one-pixel floor
32.0 mm/day, 1 km window median 9.2 mm/day, gaps 96x / 28x against the
0.33 mm/day precursor taken as line of sight. That is the derivation of the
9.2 / 32.0 mm/day floors: project-derived from the NISAR export rasters at
the scar candidates (`science/nisar-core/REPRODUCE_RESULTS.md`, Result 7),
not a published external source. The paper must cite them as
project-derived, not as published floors.

Note: `bound.py` rewrites `outputs/bound_source.csv` when it runs. The
regenerated file adds two columns the committed file lacks
(`downslope_geometry_resolved`, `precursor_rate_assumption`) while every
value stays identical — schema drift, not a value change. Restore the file
afterwards (`git checkout -- science/nisar-core/outputs/bound_source.csv`).

Catalogue inputs for the Langtang AOI (exact adapter queries,
`apps/api/app/asf_catalog.py`, `apps/api/app/river_shift.py`): ASF GUNW
22/22 granules, GOFF 22/22; CMR GCOV PROVISIONAL 19/19, BETA 0.

Other suites on main `9c908209` (2026-12-01, no code changed): engine
dashboard+tools 123 passed; apps/tools 37 passed (requires
`PYTHONPATH=apps`); apps/api 242 passed.

## Superseding note for `science/nisar-core/REPRODUCE_RESULTS.md`

That file is a promoted science-tree file and was **not** edited. It remains
the reference for reproducing the science-tree headline results (Results
1–7). Two of its instructions are stale as written; this record supersedes
them without touching the file:

- **Clone URL.** Its §0 clones `https://github.com/moshiour0/SARGuardian.git`.
  The monorepo is `moshiour0/SARGuardian-Monorepo`; clone that instead.
- **Working directory.** Its commands assume the working directory is the
  science tree itself (`src/`, `tests/`, `outputs/` relative). From the
  monorepo root, first run `cd science/nisar-core`.

## What cannot be reproduced yet

- **The pilot re-run on 006d4cd.** Prepared in full (run spec, dispatch
  route, pre-registration) but NOT dispatched. Dispatch needs owner approval
  of the dispatch gate (repo variable
  `MONOREPO_DISPLACEMENT_ACTIONS_ENABLED` exactly `true`) and of the dispatch
  itself.
- **The calibration run (criteria C1–C6).** Needs a workflow run and owner
  approval of the control polygons (D3) and the C3 target (D2) first.
  Calibration verdict: NOT_CALIBRATED.
- **Independent ground truth for the deformation.** None exists: no GNSS, no
  field survey, no optical confirmation of the displacement field. The scar
  mapping confirms where the scar is, not how fast it moved beforehand.
- **GUNW over the source zone in the monsoon** (1–3% coverage ascending),
  and **January to mid-June 2026** (no NISAR product released for
  acquisitions in that window).
- **A tighter bound than the floor.** Any precursor slower than the measured
  floor is invisible to this product.

## Corrections recorded with this record

- Calibration report §4 scar-floor medians 35.00 / 21.02 mm/day are
  median-high values; the standard medians are 33.51 / 19.81 mm/day.
  Per-pair values are unchanged.
- The policy JSON records calibration criterion C5 as PARTIAL; the
  calibration report §2 records C5 as PASS. The two frozen artifacts
  disagree and should be reconciled before submission.
- The recorded Langtang figures 44.49 mm / 3.708 mm/day do not appear in the
  stored job's per-product statistics and are 9fcb543-era, not validated
  under 006d4cd. Their rate definition is Open (44.49 mm over the 64-day
  window is ≈ 0.70 mm/day, not 3.708).

## Full record

The companion document `sarguardian-reproducibility-record.docx` (paper
files area) carries the same pins with the full command log, the artifact
map, and the paper Tables 1–3 it supports.
