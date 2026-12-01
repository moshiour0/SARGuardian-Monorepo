# Harmony Routes — Owner Decision Required

## Status

| Field | Detail |
|---|---|
| Date | 2026-12-01 |
| Status | **OPEN — owner decision required. No code changed in this task.** |
| Rule | A call kept without a working route is not an option (robust plan P1-4). This record is the decision input; it does not resolve the decision. |

## 1. The mismatch (verified in code)

The web app's `apps/web/landslide/ui/LandslidePage.tsx` presents a full
Harmony workflow — a submission panel, per-layer job tracking, AOI quality
analysis, and native source-mask verification — backed by six client calls in
`apps/web/src/api/catalog.ts`. The monorepo API (`apps/api/app/`) contains
**zero** references to Harmony: no routes, no proxy, no tests. Every one of
the six calls therefore returns 404 against the monorepo API. The page itself
says the quiet part out loud (`LandslidePage.tsx:535`): "Harmony extraction,
raster diagnostics, the science worker, callbacks, and private result delivery
are not enabled in this milestone."

A research tool cannot ship with a panel that always fails. Either the API
grows the routes or the interface stops calling them.

## 2. Inventory (all six calls)

All six are called from `LandslidePage.tsx` (call sites listed). None sends
an `Authorization` header — unlike every authenticated route in the same
file, which forwards the Firebase bearer token.

| # | Client function | Method + path | Request | What the UI does with the response |
|---|---|---|---|---|
| 1 | `inspectNisarAoiWindow` | `POST /api/harmony/jobs/{jobId}/crop-aoi` | `{ coordinates }` (jobId in path, validated `^[A-Za-z0-9_-]{1,128}$`) | AOI window read for a pasted Harmony job ID (call site :1784) |
| 2 | `verifyGunwNativeSourceMask` | `POST /api/harmony/gunw-quality/verify-source-mask` | `{ granule_name, mask_job_id, coordinates, maturity, polarization }` | Compares the native integer mask in the original HDF5 against Harmony COG pixels via authenticated remote range reads; the full HDF5 is not downloaded (call site :1964) |
| 3 | `startNisarHarmonyLayerJob` | `POST /api/harmony/extract/start` | `{ granule_name, coordinates, product_type: 'GUNW', maturity, polarization, layer_role, confirm_full_granule_layer: true }` (client validates a PR/UR GUNW granule name and a closed polygon) | Submits one granule + one variable (unwrapped_phase, coherence, connected_components, ionosphere_phase_screen[_uncertainty], mask); stores the job in `localStorage` under `sarguardian.submittedHarmonyLayerJobs.v1` (call site :1646) |
| 4 | `startGunwQualityLayers` | `POST /api/harmony/gunw-quality/start` | `{ granule_name, phase_job_id, coordinates, maturity, polarization, confirm_full_granule_layers: true, include_iono_uncertainty: true }` | Starts the companion-layer bundle for a phase job (call site :1827) |
| 5 | `getNisarHarmonyJobStatus` | `GET /api/harmony/jobs/{jobId}` | jobId in path | Polls job status for submitted jobs and for the quality bundle (call sites :1694, :1724, :1876) |
| 6 | `analyzeGunwAoiQuality` | `POST /api/harmony/gunw-quality/analyze-aoi` | `{ granule_name, polarization, coordinates, <five layer job IDs>, coherence_threshold: 0.3, [ionosphere uncertainty job ID] }` (client requires all five layer jobs first) | AOI quality analysis over the completed layer jobs (call site :1920) |

Expected response shapes are fully typed in `catalog.ts`
(`AoiWindowResponse`, `NativeSourceMaskVerificationResponse`,
`HarmonySingleLayerSubmissionResponse`, `HarmonyQualityLayerBundle`,
`HarmonyJobStatusResponse`, `GunwQualityAnalysisResponse`) — the client
contract is specified; the server side does not exist.

## 3. The two options

### Option A — Implement the six routes in the API

- Each route follows the existing auth and callback discipline (Firebase
  auth on the client calls, which today send no token; HMAC-signed worker
  callbacks; persistence in Supabase with owner filtering; optimistic
  concurrency where state changes).
- New questions the implementation must answer first: which NASA Harmony /
  Earthdata credential the API uses to submit jobs (the API currently holds
  an Earthdata token only as a GitHub repo secret for the workflows, not as
  an API credential); where submitted Harmony job records live (Supabase
  table + RLS, or ephemeral); what the rate and cost envelope is for
  proxying full-granule extractions; and how job status polling is bounded.
- Tests: API tests in the existing style per route, plus a web test that
  fails on a 404.
- Risk: implementing routes to match an underspecified client could create
  a second, weaker API surface. Any new route follows the existing auth and
  callback discipline or it is not merged.

### Option B — Remove the calls and the interface that depends on them

- Delete the six client functions (or gate them behind an explicit
  "not available" state), remove the Harmony submission panel, quality
  bundle, and source-mask verification UI from `LandslidePage.tsx`, and
  remove the `localStorage` submitted-jobs persistence.
- The Harmony workflow then returns only if and when the API implements it;
  the page stops advertising a workflow it cannot run.
- Risk: none to the running system; the cost is the loss of a visible
  (but non-functional) workflow.

## 4. What was decided here

Nothing. This task deliberately made no code change to the Harmony calls:
implementing half a proxy would create the weaker surface the plan warns
about, and deleting the UI without the owner would remove a workflow the
owner may intend to build. The decision is the owner's, per call or for
the workflow as a whole.

## 5. Acceptance test (for whichever option is chosen)

A crawl or test pass over the landslide workspace produces no 404 from the
app's own API calls; every Harmony call in the client maps to a route in the
API or no longer exists.
