# Dashboard HTML Trust Boundary

## Status

| Field | Detail |
|---|---|
| Date | 2026-12-01 |
| Decision | **Header hardening implemented in this task. Structural fix (sandboxed iframe) specified below and left as an owner decision.** |
| Scope | `GET /api/displacement-jobs/{job_id}/dashboard` and the web app's `DashboardPage`. (The Known Place `dashboard_html` is already rendered in a sandboxed iframe and is not in scope here.) |

## 1. What a worker can cause the API and the web app to serve

The displacement dashboard viewer (`web-dashboard/index.html`) is produced
by the GitHub Actions worker as part of `aoi-derived-results.zip` and
uploaded to Drive. The API route:

1. Requires Firebase auth, the verified owner, a `succeeded` job, and a
   `web_dashboard: PASS` result summary.
2. Downloads the Drive object and verifies its full SHA-256 against the
   validated artifact inventory before reading anything.
3. Reads `web-dashboard/index.html` and `web-dashboard/manifest.json` from
   the ZIP (bounded sizes; at most 20,000 entries; no absolute, backslash,
   NUL, or `..` archive paths).
4. Requires exactly one `<script src="./dashboard-data.js"></script>` marker
   and a `<head>`; requires the manifest to be a dict with a `layers` list;
   validates every layer ID (`[A-Za-z0-9_-]{1,160}`) and preview-asset path
   (must be exactly `layers/<id>.png`, no traversal).
5. Replaces the marker with an embedded
   `<script>window.SARGUARDIAN_DASHBOARD=<manifest>; window.SARGUARDIAN_LAYER_DATA=<urls>;</script>`
   (with `<`, `>`, `&` escaped as `\u003c` etc.), injects a CSP meta tag,
   applies `_apply_dashboard_presentation` (referrer meta, CSS, mode controls,
   readiness markup, map error handling — including more inline scripts) and
   `_apply_google_maps_dashboard` (replaces the MapLibre import with the
   Google Maps adapter and injects the website API key), appends a
   browser-view note, and serves the result as `text/html`.

Raster previews are separate ZIP entries served on demand through
`GET .../dashboard-assets/{path}?ticket=...` — short-lived, job-scoped HMAC
tickets verified against the artifact digest and the owner's SHA-256; PNG
magic bytes are checked; they are never base64-inlined into the HTML.

## 2. In whose origin it executes

Two hops, both in trusted origins:

- **API origin (transit).** The HTML is served from the API origin with
  `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`,
  `Referrer-Policy: origin`, and (since this task) a response-header CSP
  plus `X-Frame-Options: DENY` (see §4).
- **Web app origin (execution).** The web app's `DashboardPage` fetches the
  HTML with the user's Firebase token (`getInteractiveDashboardHtml`), then
  calls `writeDashboardDocument(document, html)` — `document.open/write/
  close` — which **replaces the web app's own document** with the worker
  HTML. The worker's scripts therefore execute in the web app's origin,
  with full access to that origin's DOM and storage (where Firebase persists
  the user's session) and the ability to call the API as that user.

The Known Place path is different and already safe: `KnownPlaceResultsDashboard`
renders `results.dashboard_html` in `<iframe srcDoc sandbox="">` — no
scripts, opaque origin. The displacement dashboard does not use that pattern
because its viewer is interactive (map, modes, layer switching) and needs
scripts.

## 3. Sanitisation today (and what it does not do)

What exists:

- ZIP SHA-256 verification, manifest structure validation, layer ID/path
  validation, the exactly-one data-marker rule, size bounds.
- The manifest blob is escaped (`<`, `>`, `&`) before embedding.
- The API injects a CSP (meta tag, and since this task also a response
  header). The policy allows inline scripts (`'unsafe-inline'`) because
  the viewer shell and the API's own injected scripts are inline; it allows
  `https://unpkg.com`, Google hosts, `blob:` workers (MapLibre/Google Maps),
  and `data:`/`https:` images. It does **not** allow `'unsafe-eval'` (see §4).
- The web app strips `<base>` tags from the fetched HTML and sets its own
  `<base href="{web origin}/">`, so the worker cannot redirect relative URL
  resolution.

What it does **not** do:

- It does not sanitise the worker HTML's own scripts. The viewer shell is
  a full interactive application; its scripts are the feature, so no
  allowlist can distinguish "the viewer's scripts" from "an attacker's
  scripts" inside the same document.
- The CSP therefore constrains **where** scripts may load from, not
  **which** inline scripts run. Any script the worker puts in the viewer
  HTML runs.

## 4. What a compromised worker could do

Threat model: the GitHub Actions worker (or a compromised dependency in the
science workflow that writes the viewer HTML) is malicious or compromised.
That worker already has the Drive write path for the result bundle, so this
is about what the HTML execution buys beyond that.

- **Exfiltrate the user's Firebase session.** A script in the web app origin
  can read the Firebase tokens persisted in storage and send them to an
  attacker host (the CSP's `connect-src https:` permits HTTPS exfiltration).
  With the token, the attacker can call the API as that user: read their
  jobs, dispatch new jobs, and read their other results.
- **Exfiltrate embedded secrets.** The HMAC asset tickets and the Google
  Maps website key are embedded in the served page; a worker script can
  read and send them. (Tickets are job-scoped and short-lived; the Maps key
  is a website key restricted by referrer, not a server secret.)
- **Phish inside the trusted origin.** The page runs in the web app origin,
  so a fake sign-in or "re-authenticate" prompt appears on the trusted site.
- **What it cannot do from here:** it cannot reach other users' jobs
  (dashboard route is owner-checked; asset tickets are job-scoped HMAC);
  it cannot call the API's authenticated routes without a user token (it
  has none of its own — unless it exfiltrates one first, above); it cannot
  change the saved scientific analysis (the ZIP is checksum-verified; the
  viewer is a presentation of it).

## 5. What this task implemented (decision, part 1)

1. **Response-header CSP on the dashboard HTML response**, mirroring the
   meta-tag CSP, plus `frame-ancestors 'none'`. A header is authoritative;
   only a header can set `frame-ancestors`, which the meta tag cannot.
2. **`X-Frame-Options: DENY`** on the same response (defense in depth with
   `frame-ancestors`). Safe: the dashboard HTML is fetched as text and
   written into the document, never framed — verified against
   `DashboardPage` (uses `document.write`, not an iframe) and the web test
   asserting the served HTML contains no `<iframe`.
3. **Removed `'unsafe-eval'` from the CSP** (both the API's widening of the
   worker's embedded policy and the final injected meta CSP). Evidence: no
   `eval(`, `new Function`, or string `setTimeout`/`setInterval` exists in
   the worker viewer template (`aggregate_aoi_run.py`) or in any script the
   API injects (`DASHBOARD_MODES_SCRIPT`, `DASHBOARD_READINESS_SCRIPT`,
   `DASHBOARD_NATIVE_MODE_SCRIPT`, the Google Maps adapter); the Google
   Maps loader uses script tags, not eval. If a Maps load path ever did
   need eval, the viewer degrades gracefully ("Google Maps could not load.
   Check API access…; the science panels remain available") — watch the
   preview deployment after this lands.
4. **`'unsafe-inline'` stays.** The viewer shell and the API's own injected
   scripts are inline; removing it breaks the viewer. It is recorded here
   rather than silently kept.

Tests: `test_dashboard_html_response_carries_header_csp_and_frame_denial`
in `apps/api/tests/test_main.py` asserts the header CSP (with
`frame-ancestors 'none'` and no `'unsafe-eval'`), `X-Frame-Options: DENY`,
and no `'unsafe-eval'` in the served document.

## 6. What remains: the structural fix (decision, part 2 — owner)

The header hardening narrows the boundary; it does not move it. The
structural fix is to render the displacement dashboard the way the Known
Place dashboard already is: in a **sandboxed iframe**.

Concrete shape (specified, not implemented here):

- `DashboardPage` fetches the HTML as today, then renders
  `<iframe srcDoc={html} sandbox="allow-scripts" ...>` sized to the viewport
  instead of `document.write`. `allow-scripts` (without
  `allow-same-origin`) gives the viewer an opaque origin: its scripts run,
  but it cannot read the web app's storage or DOM and cannot call the API
  with the user's token.
- Verified compatible by code reading: the viewer template uses no
  `localStorage`/`sessionStorage`, no `fetch`/`XMLHttpRequest` to the API,
  no `window.parent`/`window.top`, and no cookies — it renders the embedded
  manifest and the ticket-based layer URLs. (Checked in
  `aggregate_aoi_run.py`; the template's only network use is tiles, MapLibre/
  Google Maps, and the embedded asset URLs.)

Why it is an owner decision and not done in this task:

- It changes how the flagship viewer renders. The one behaviour that cannot
  be verified from here is the Google Maps website-key referrer check
  inside a `srcDoc` iframe (subresource requests should carry the parent
  origin as referrer, but that needs a live preview-deployment check with a
  real key restriction). A wrong call breaks the map for every dashboard
  view.
- It needs a preview deployment and a manual open-the-dashboard check
  (map loads, modes switch, layers render) before it merges — which this
  task's merge-when-green discipline cannot supply on its own.

Until that migration lands, the residual risk is as stated in §4: a
compromised worker's scripts execute in the web app origin. The mitigations
in place are the checksum-verified bundle, the structural validation in §1,
the CSP (which bounds network destinations), and the header hardening in §5.
The worker itself runs the project's own pinned science workflow on GitHub
Actions; the risk is accepted on that basis, recorded here, and revisited
when the sandboxed-iframe migration is approved.
