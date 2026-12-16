-- Row-level security on every table. The API runs each request as the signed-in caregiver
-- (role "authenticated"), so these policies apply to it as well.

do $$
declare t text;
begin
  foreach t in array array[
    'caregiver_account', 'consent_record', 'profile_version', 'postcode_centroid', 'provider', 'service',
    'service_language', 'service_schedule', 'service_cost', 'service_eligibility_rule',
    'service_coverage_area', 'home_profile', 'room', 'assessment', 'media_asset', 'concern', 'detection',
    'ranking_config', 'recommendation_run', 'recommendation_item', 'run_concern'
  ] loop
    execute format('alter table %I enable row level security', t);
    -- Supabase grants broad table rights by default. Start from none and add only what is needed.
    execute format('revoke all on %I from anon, authenticated', t);
  end loop;
end $$;

-- Reference and directory: read only -----------------------------------------

grant select on postcode_centroid, ranking_config, provider, service, service_language, service_schedule,
  service_cost, service_eligibility_rule, service_coverage_area to authenticated;

create policy read_all on postcode_centroid for select to authenticated using (true);
create policy read_all on ranking_config for select to authenticated using (true);
create policy read_listed on service for select to authenticated
  using (status = 'active' and verification_status = 'verified');

-- These look up `service` as the caller, so its policy above decides what is visible.
create policy read_listed on provider for select to authenticated
  using (exists (select 1 from service s where s.provider_id = provider.id));
create policy read_listed on service_language for select to authenticated
  using (exists (select 1 from service s where s.id = service_id));
create policy read_listed on service_schedule for select to authenticated
  using (exists (select 1 from service s where s.id = service_id));
create policy read_listed on service_cost for select to authenticated
  using (exists (select 1 from service s where s.id = service_id));
create policy read_listed on service_eligibility_rule for select to authenticated
  using (exists (select 1 from service s where s.id = service_id));
create policy read_listed on service_coverage_area for select to authenticated
  using (exists (select 1 from service s where s.id = service_id));

-- Caregiver rows: own rows only ----------------------------------------------

do $$
declare t text;
begin
  foreach t in array array[
    'caregiver_account', 'consent_record', 'profile_version', 'home_profile', 'room', 'assessment',
    'concern', 'recommendation_run'
  ] loop
    execute format(
      'create policy own_rows on %I for all to authenticated
         using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()))', t);
  end loop;
end $$;

grant select, insert on caregiver_account, consent_record, profile_version, home_profile, room, assessment,
  concern, recommendation_run to authenticated;

-- Saved answers and runs are history. Only these columns may ever change.
grant update (language) on caregiver_account to authenticated;
grant update (withdrawn_at) on consent_record to authenticated;
grant update (is_current) on profile_version to authenticated;
grant update (user_id) on home_profile to authenticated;
grant update (state, last_assessed_at) on room to authenticated;
grant update (status) on concern to authenticated;
grant update (status) on recommendation_run to authenticated;

-- Rows owned through a parent.
grant select, insert on media_asset, detection, recommendation_item, run_concern to authenticated;

create policy own_rows on media_asset for all to authenticated
  using (exists (select 1 from assessment a where a.id = assessment_id))
  with check (exists (select 1 from assessment a where a.id = assessment_id));
create policy own_rows on detection for all to authenticated
  using (exists (select 1 from assessment a where a.id = assessment_id))
  with check (exists (select 1 from assessment a where a.id = assessment_id));
create policy own_rows on recommendation_item for all to authenticated
  using (exists (select 1 from recommendation_run r where r.id = run_id))
  with check (exists (select 1 from recommendation_run r where r.id = run_id));
create policy own_rows on run_concern for all to authenticated
  using (exists (select 1 from recommendation_run r where r.id = run_id))
  with check (exists (select 1 from recommendation_run r where r.id = run_id)
    and exists (select 1 from concern c where c.id = concern_id));
