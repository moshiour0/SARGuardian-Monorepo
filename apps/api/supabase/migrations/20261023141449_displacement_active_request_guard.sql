-- STALE COPY - DO NOT USE FOR MIGRATIONS.
-- This file is a stale copy of the canonical migration
-- infrastructure/supabase/migrations/20261106000856_20261023141449_displacement_active_request_guard.sql, kept only so the
-- app folder does not silently diverge further. The canonical set
-- (12 files) is the only migration source and matches the live
-- database exactly. See docs/known-place-requests-ddl.md for the
-- two-copy resolution.
-- One account may have only one live workflow for one immutable AOI/date
-- request. Terminal records remain available as account history.
begin;

create unique index if not exists displacement_jobs_one_active_request_per_owner_idx
  on public.displacement_jobs (owner_uid, md5(aoi_wkt), start_date, end_date)
  where state in ('queued', 'dispatching', 'running');

comment on index public.displacement_jobs_one_active_request_per_owner_idx is
  'Prevents duplicate active displacement workflows for an account and immutable request.';

commit;
