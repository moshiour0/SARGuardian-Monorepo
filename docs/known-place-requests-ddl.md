# Known Place Requests — DDL and the Two-Copy Resolution

## Status

| Field | Detail |
|---|---|
| Date | 2026-12-01 |
| Decision | The app-folder migration copy is a **stale pointer copy, not a migration source**. The canonical migration set is `infrastructure/supabase/migrations/` (12 files, matching the live database exactly). |
| Live project | `qbmhpdprvxssqinnommz` (ap-northeast-1) |

## 1. The DDL

Derived from the canonical migration
`infrastructure/supabase/migrations/20261106171458_known_place_request_ownership.sql`
and the live table definition — not from memory. The canonical file is the
migration source; this document is the reader-facing record of what it defines.

```sql
create table public.known_place_requests (
  request_id uuid primary key,
  owner_uid text not null check (length(btrim(owner_uid)) > 0),
  request_kind text not null check (request_kind in ('generic', 'paper_reproduction')),
  dispatch_state text not null default 'dispatching'
    check (dispatch_state in ('dispatching', 'dispatched', 'dispatch_failed')),
  created_at timestamptz not null default now()
);

comment on table public.known_place_requests is
  'Private server-side owner mapping for Known Place workflow request IDs; no AOI or science payload is stored.';

alter table public.known_place_requests enable row level security;

-- Default privileges were hardened for public tables. Revoke browser and
-- default grants explicitly, then allow only the API server's service role.
revoke all on table public.known_place_requests from public, anon, authenticated, service_role;
grant select, insert, update on table public.known_place_requests to service_role;
```

Five columns: `request_id`, `owner_uid`, `request_kind`, `dispatch_state`,
`created_at`. The table stores only correlation/ownership metadata — no AOI,
polygon, or science payload.

## 2. Access decision (recorded, by design)

- Row Level Security is enabled.
- `public`, `anon`, `authenticated`, and `service_role` are revoked, then
  `service_role` alone is granted `select, insert, update`.
- There is **no owner policy** on this table: ownership is enforced
  server-side by the API (which reads the mapping with the service-role key
  and filters by the verified Firebase UID), not by a database policy. This
  matches the migration's own comment and is intentional — a browser client
  must never be able to enumerate request IDs or owners.

## 3. The two-copy state, resolved

`apps/api/supabase/migrations/` holds 7 files under their original version
names. They are stale: they match only the first 7 canonical migrations, and
anyone migrating from the app folder would silently miss retention, hardening,
and ownership migrations. Parity by copying is the weakest option — it
recreates the drift — so the app-folder files are **not** brought to parity.
Each carries a pointer header stating it is a stale copy, naming its canonical
file, and directing readers to `infrastructure/supabase/migrations/`.

Files the app folder is missing (canonical names):

| Canonical file | What it adds |
|---|---|
| `20261106000928_20261105205909_catalog_preflight_retention.sql` | Catalog preflight retention |
| `20261106064055_20261106100000_public_default_privileges_hardening.sql` | Public default-privilege hardening |
| `20261106133548_processing_jobs_preflight_id_index.sql` | Processing-jobs preflight index |
| `20261106134132_optimize_owner_read_rls_initplan.sql` | Owner-read RLS initplan optimisation |
| `20261106171458_known_place_request_ownership.sql` | This table (`known_place_requests`) |

## 4. Why the app-folder copy cannot simply be completed

Adding the 5 missing files to `apps/api/supabase/migrations/` is blocked by
the snapshot gate: new files under a promoted prefix fail the "Exact Git blob
and source-history integrity" check as "extra". Completing the copy needs a
snapshot re-import (owner call), and is not attempted here. The pointer-header
resolution above is the gate-conforming part: no reader can mistake the stale
copy for the migration source, and the DDL is published here where a reader
expects it.

## 5. Live-schema verification (read-only)

Run after any change; the live schema must still match the repository:

- `supabase_migrations.schema_migrations`: 12 records.
- Column counts: `displacement_jobs` 28, `river_shift_jobs` 27,
  `processing_jobs` 13, `catalog_preflights` 7, `known_place_requests` 5.

Verification run 2026-12-01 (read-only queries against
`qbmhpdprvxssqinnommz`): recorded in the work log; the counts above held.
