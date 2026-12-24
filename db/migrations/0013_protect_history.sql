-- Closes the gaps left by 0010 for a caregiver who reaches the database directly instead of through the
-- API. Saved answers, results and consents cannot be rewritten, and no row can point at another
-- caregiver's. Safe to run again. Run it again after 0010.

begin;

-- Results --------------------------------------------------------------------

-- One current result per caregiver.
update recommendation_run r set status = 'outdated'
where status = 'current' and exists (
  select 1 from recommendation_run n
  where n.account_id = r.account_id and n.status = 'current' and (n.created_at, n.id) > (r.created_at, r.id));
create unique index if not exists one_current_run on recommendation_run (account_id) where status = 'current';

-- The result must use the caregiver's own answers.
drop policy own_rows on recommendation_run;
create policy own_rows on recommendation_run for all to authenticated
  using (account_id = (select auth.uid()))
  with check (account_id = (select auth.uid())
    and exists (select 1 from care_profile_version v where v.id = profile_version_id));

-- Details can be added only in the transaction that creates their parent: now() is the time the
-- transaction started, and created_at cannot be chosen (see the grants below). ------------------------

create or replace function pg_temp.only_when_new(child text, parent_is_new text) returns void
language plpgsql as $$
begin
  execute format('drop policy if exists add_when_new on %I', child);
  execute format('create policy add_when_new on %I as restrictive for insert to authenticated
                    with check (%s)', child, parent_is_new);
end $$;

select pg_temp.only_when_new(t,
  'exists (select 1 from care_profile_version v where v.id = profile_version_id and v.created_at = now())')
from unnest(array['profile_need', 'profile_service_type', 'profile_language']) t;
select pg_temp.only_when_new(t,
  'exists (select 1 from recommendation_run r where r.id = run_id and r.created_at = now())')
from unnest(array['recommendation_item', 'run_concern']) t;
select pg_temp.only_when_new('item_reason',
  'exists (select 1 from recommendation_item i join recommendation_run r on r.id = i.run_id
           where i.id = item_id and r.created_at = now())');

-- Consent: a withdrawal is final, and giving consent again adds a new row ----

-- The real time, not the time the request started, so the history stays in order.
alter table consent_record alter column given_at set default clock_timestamp();
drop policy if exists withdraw_once on consent_record;
create policy withdraw_once on consent_record as restrictive for update to authenticated
  using (withdrawn_at is null)
  with check (withdrawn_at between given_at and clock_timestamp());

-- The database sets these times and states, never the caller.
do $$
declare t text; cols text;
begin
  foreach t in array array['consent_record', 'care_profile_version', 'recommendation_run'] loop
    select string_agg(quote_ident(column_name), ', ') into cols
    from information_schema.columns
    where table_schema = 'public' and table_name = t and is_generated = 'NEVER'
      and column_name not in ('created_at', 'given_at', 'withdrawn_at');
    execute format('revoke insert on %I from authenticated', t);
    execute format('grant insert (%s) on %I to authenticated', cols, t);
  end loop;
end $$;

-- Home -----------------------------------------------------------------------

-- Deleting an assessment keeps its concerns, because saved results point at them.
alter table concern drop constraint concern_assessment_id_fkey;
alter table concern add constraint concern_assessment_id_fkey
  foreign key (assessment_id) references assessment on delete set null;

drop policy own_rows on concern;
create policy own_rows on concern for all to authenticated
  using (exists (select 1 from room r where r.id = room_id))
  with check (exists (select 1 from room r where r.id = room_id)
    and (assessment_id is null or exists (select 1 from assessment a where a.id = assessment_id)));

drop policy own_rows on detection;
create policy own_rows on detection for all to authenticated
  using (exists (select 1 from assessment a where a.id = assessment_id))
  with check (exists (select 1 from assessment a where a.id = assessment_id)
    and (concern_id is null or exists (select 1 from concern c where c.id = concern_id))
    and (media_upload_id is null or exists (select 1 from media_upload m where m.id = media_upload_id)));

commit;
