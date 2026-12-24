-- Every access rule, after 0009. Replaces the rules from 0002, 0003 and 0005, which 0009 removed.
-- The API runs each request as the signed-in caregiver (role "authenticated"), so these apply to it too.
-- Safe to run again, but then run 0013_protect_history.sql again too, because this resets its rules.

begin;

do $$
declare t text;
begin
  for t in select tablename from pg_tables where schemaname = 'public' and tablename <> 'spatial_ref_sys' loop
    execute format('alter table %I enable row level security', t);
    -- Supabase grants broad table rights by default. Start from none and add only what is needed.
    execute format('revoke all on %I from anon, authenticated', t);
  end loop;
  for t in select format('%I on %I', policyname, tablename) from pg_policies where schemaname = 'public' loop
    execute 'drop policy ' || t;
  end loop;
end $$;

-- Reference tables: read only ------------------------------------------------

do $$
declare t text;
begin
  foreach t in array array[
    'postcode_area', 'service_category', 'language', 'reason_code', 'hazard_class', 'hazard_rule',
    'hazard_category_map', 'need_category_map', 'ranking_config_version'
  ] loop
    execute format('grant select on %I to authenticated', t);
    execute format('create policy read_all on %I for select to authenticated using (true)', t);
  end loop;
end $$;

-- Directory: only active, verified services (Figure 4.8) ---------------------

grant select on provider, service, service_language, service_schedule, eligibility_rule,
  service_coverage_area to authenticated;

create policy read_listed on service for select to authenticated
  using (availability = 'active' and verification_status = 'verified');

-- These look up `service` as the caller, so its rule above decides what is visible.
create policy read_listed on provider for select to authenticated
  using (exists (select 1 from service s where s.provider_id = provider.id));
create policy read_listed on service_language for select to authenticated
  using (exists (select 1 from service s where s.id = service_id));
create policy read_listed on service_schedule for select to authenticated
  using (exists (select 1 from service s where s.id = service_id));
create policy read_listed on eligibility_rule for select to authenticated
  using (exists (select 1 from service s where s.id = service_id));
create policy read_listed on service_coverage_area for select to authenticated
  using (exists (select 1 from service s where s.id = service_id));

-- Curator console and drafts: no access from the app yet. The curator role comes with the console
-- (Figure 4.7). service_fact, curator, service_verification, import_batch, import_row_error and
-- audit_change have RLS on and no grants.

-- Caregiver rows that name their owner ---------------------------------------

create policy own_rows on caregiver_account for all to authenticated
  using (id = (select auth.uid())) with check (id = (select auth.uid()));

do $$
declare t text;
begin
  foreach t in array array[
    'consent_record', 'profile_draft', 'care_recipient', 'recommendation_run', 'shortlist_item', 'home_profile'
  ] loop
    execute format(
      'create policy own_rows on %I for all to authenticated
         using (account_id = (select auth.uid())) with check (account_id = (select auth.uid()))', t);
  end loop;
end $$;

-- Feedback must be on one of the caregiver's own results.
create policy own_rows on feedback for all to authenticated
  using (account_id = (select auth.uid()))
  with check (account_id = (select auth.uid())
    and exists (select 1 from recommendation_item i where i.id = item_id));

-- Rows owned through a parent. Each check looks the parent up as the caller, so the parent's own
-- rule decides.

create or replace function pg_temp.through(child text, parent text, link text) returns void language plpgsql as $$
begin
  execute format(
    'create policy own_rows on %I for all to authenticated
       using (exists (select 1 from %I p where p.id = %I))
       with check (exists (select 1 from %I p where p.id = %I))',
    child, parent, link, parent, link);
end $$;

select pg_temp.through('care_profile_version', 'care_recipient', 'care_recipient_id');
select pg_temp.through('profile_need', 'care_profile_version', 'profile_version_id');
select pg_temp.through('profile_service_type', 'care_profile_version', 'profile_version_id');
select pg_temp.through('profile_language', 'care_profile_version', 'profile_version_id');
select pg_temp.through('recommendation_item', 'recommendation_run', 'run_id');
select pg_temp.through('item_reason', 'recommendation_item', 'item_id');
select pg_temp.through('room', 'home_profile', 'home_profile_id');
select pg_temp.through('assessment', 'room', 'room_id');
select pg_temp.through('concern', 'room', 'room_id');
select pg_temp.through('concern_event', 'concern', 'concern_id');
select pg_temp.through('fix', 'concern', 'concern_id');
select pg_temp.through('measurement', 'assessment', 'assessment_id');
select pg_temp.through('derived_media', 'assessment', 'assessment_id');
select pg_temp.through('detection', 'assessment', 'assessment_id');

-- Both parents must be the caller's.
create policy own_rows on run_concern for all to authenticated
  using (exists (select 1 from recommendation_run r where r.id = run_id))
  with check (exists (select 1 from recommendation_run r where r.id = run_id)
    and exists (select 1 from concern c where c.id = concern_id));
create policy own_rows on media_upload for all to authenticated
  using (exists (select 1 from room r where r.id = room_id))
  with check (exists (select 1 from room r where r.id = room_id)
    and (assessment_id is null or exists (select 1 from assessment a where a.id = assessment_id)));

-- What a caregiver may do ----------------------------------------------------

grant select, insert on caregiver_account, consent_record, care_recipient, care_profile_version,
  profile_need, profile_service_type, profile_language, recommendation_run, recommendation_item,
  item_reason, run_concern, feedback, home_profile, room, assessment, media_upload, concern,
  concern_event, detection to authenticated;
grant select on derived_media, measurement, fix to authenticated;
grant select, insert, update, delete on profile_draft to authenticated;
grant select, insert, delete on shortlist_item to authenticated;
grant delete on assessment, media_upload to authenticated;

-- Saved answers and runs are history. Only these columns may ever change.
grant update (preferred_language, deletion_requested_at) on caregiver_account to authenticated;
grant update (withdrawn_at) on consent_record to authenticated;
grant update (is_current) on care_profile_version to authenticated;
grant update (status) on recommendation_run to authenticated;
grant update (label, state, last_assessed_at, last_reconfirmed_at, state_updated_at) on room to authenticated;
grant update (status, last_confirmed_at, resolved_at, updated_at) on concern to authenticated;
grant update (status, done_at) on fix to authenticated;

-- The profile functions run as the caller, so the rules above still apply inside them.
revoke all on function profile_fields(jsonb), profile_children(uuid, jsonb),
  add_care_profile_version(uuid, jsonb), profile_answers(uuid) from public, anon;
grant execute on function profile_fields(jsonb), profile_children(uuid, jsonb),
  add_care_profile_version(uuid, jsonb), profile_answers(uuid) to authenticated;

commit;
