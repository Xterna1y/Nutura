-- Brings the tables in line with Figures 4.1 to 4.5 (NUTURA_KiHurn_Figures_aligned).
-- Run once, after 0008_reference_data.sql and before 0010_rls.sql. Tables and columns are renamed in
-- place, so every row is kept. Data that changes shape is moved, and checked before the old column goes.
-- docs/schema_vs_diagrams.md lists what the database keeps that the figures do not show yet.

begin;

-- Every access rule is rebuilt in 0010, after the columns they use have moved. Until then RLS stays on
-- with no rules, so a caregiver can read nothing.
do $$
declare p record;
begin
  for p in select tablename, policyname from pg_policies where schemaname = 'public' loop
    execute format('drop policy %I on %I', p.policyname, p.tablename);
  end loop;
end $$;

-- Postcodes first, because the care profile and service now point at them.
alter table postcode_centroid rename to postcode_area;
alter table postcode_area rename column geom to centroid;
alter table postcode_area alter column postcode type char(5);
alter table postcode_area add column state text;
update postcode_area set state = case
  when postcode between '50000' and '60999' then 'Kuala Lumpur'
  when postcode between '62000' and '62999' then 'Putrajaya'
  else 'Selangor' end;
alter table postcode_area alter column state set not null;

-- 4.2 Account and consent ----------------------------------------------------

alter table caregiver_account rename column user_id to id;
alter table caregiver_account drop constraint caregiver_account_language_check;
alter table caregiver_account rename column language to preferred_language;
alter table caregiver_account alter column preferred_language type char(2);
alter table caregiver_account add constraint caregiver_account_preferred_language_check
  check (preferred_language in ('en', 'ms'));
alter table caregiver_account add column deletion_requested_at timestamptz;

alter table consent_record rename column user_id to account_id;
alter table consent_record rename column purpose to consent_type;
alter table consent_record rename column notice_version to policy_version;
alter table consent_record rename column granted_at to given_at;
alter table consent_record drop constraint consent_record_purpose_check;
-- It covers video too.
update consent_record set consent_type = 'home_media' where consent_type = 'home_photo';
alter table consent_record add constraint consent_record_consent_type_check
  check (consent_type in ('general', 'home_media'));
-- Worked out from withdrawn_at, so the two can never disagree.
alter table consent_record add column status text
  generated always as (case when withdrawn_at is null then 'given' else 'withdrawn' end) stored;

create table profile_draft (
  id uuid primary key default gen_random_uuid(),
  account_id uuid not null unique references caregiver_account on delete cascade,
  answers jsonb not null default '{}',
  current_step smallint not null default 0,
  updated_at timestamptz not null default now()
);

create table care_recipient (
  id uuid primary key default gen_random_uuid(),
  account_id uuid not null unique references caregiver_account on delete cascade,
  created_at timestamptz not null default now()
);
insert into care_recipient (account_id) select distinct user_id from profile_version;

-- 4.2 Care profile: the answers move out of one JSON column into columns and three child tables.
alter table profile_version rename to care_profile_version;
alter table care_profile_version add column care_recipient_id uuid references care_recipient on delete cascade;
update care_profile_version v set care_recipient_id = r.id from care_recipient r where r.account_id = v.user_id;
alter table care_profile_version alter column care_recipient_id set not null;
alter table care_profile_version
  add column postcode char(5) references postcode_area,
  add column max_distance_km numeric(5, 1), -- empty means any distance
  add column budget_amount numeric(10, 2), -- top of the band; empty for "over RM3,000" and "not sure"
  add column budget_unit text check (budget_unit in ('visit', 'day', 'month')),
  add column budget_band text, -- the answer as given, because two bands have no top
  add column schedule_pref text[] not null default '{}',
  add column dementia_stage text,
  add column age_band text,
  add column residency_status text,
  add column income_band text,
  add column diagnosis_status text,
  add column referral_status text,
  add column oku_card text,
  add column any_language boolean not null default false,
  add column input_modes jsonb not null default '{}';
alter table care_profile_version add constraint care_profile_version_care_recipient_id_version_no_key
  unique (care_recipient_id, version_no);

create table profile_need (
  id uuid primary key default gen_random_uuid(),
  profile_version_id uuid not null references care_profile_version on delete cascade,
  need_code text not null,
  value text not null,
  unique (profile_version_id, need_code)
);

create table profile_service_type (
  profile_version_id uuid not null references care_profile_version on delete cascade,
  category_code text not null references service_category,
  source text not null default 'chosen' check (source in ('chosen', 'suggested')),
  primary key (profile_version_id, category_code)
);

create table profile_language (
  profile_version_id uuid not null references care_profile_version on delete cascade,
  language_code text not null references language,
  primary key (profile_version_id, language_code)
);

-- The one place answers are turned into columns. The API and the move below both use it.
create function profile_fields(
  answers jsonb,
  out postcode char(5), out max_distance_km numeric, out budget_amount numeric, out budget_unit text,
  out budget_band text, out schedule_pref text[], out dementia_stage text, out age_band text,
  out residency_status text, out income_band text, out diagnosis_status text, out referral_status text,
  out oku_card text, out any_language boolean, out input_modes jsonb
) language sql immutable set search_path = public as $$
  select
    answers -> 'area' ->> 'postcode',
    case when answers ->> 'distance_limit_km' = 'ANY' then null else (answers ->> 'distance_limit_km')::numeric end,
    case answers ->> 'budget_band'
      when 'FREE_ONLY' then 0 when 'U500' then 500 when 'RM500_1500' then 1500 when 'RM1500_3000' then 3000
    end,
    case when answers ->> 'budget_band' in ('FREE_ONLY', 'U500', 'RM500_1500', 'RM1500_3000') then 'month' end,
    answers ->> 'budget_band',
    array(select jsonb_array_elements_text(coalesce(answers -> 'schedule_slots', '[]'))),
    answers ->> 'stage',
    answers ->> 'age_band',
    answers ->> 'citizenship',
    answers ->> 'income_band',
    answers ->> 'diagnosis_status',
    answers ->> 'referral_status',
    answers ->> 'oku_status',
    coalesce(answers -> 'languages' ? 'ANY', false),
    coalesce(answers -> 'input_modes', '{}')
$$;

create function profile_children(version_id uuid, answers jsonb) returns void
language sql set search_path = public as $$
  insert into profile_need (profile_version_id, need_code, value)
    select version_id, k, answers ->> k
    from unnest(array['caregiver_break', 'can_escort', 'mobility', 'recent_fall', 'wandering',
                      'supervision_need', 'personal_care', 'nursing_need']) k
    where jsonb_typeof(answers -> k) = 'string';
  -- Empty means the caregiver chose "Suggest for me".
  insert into profile_service_type (profile_version_id, category_code)
    select distinct version_id, c from jsonb_array_elements_text(coalesce(answers -> 'categories_sought', '[]')) c;
  insert into profile_language (profile_version_id, language_code)
    select distinct version_id, l from jsonb_array_elements_text(coalesce(answers -> 'languages', '[]')) l
    where l <> 'ANY';
$$;

-- Saves a new version and makes it the current one. Runs as the caller, so RLS applies.
create function add_care_profile_version(recipient uuid, answers jsonb) returns uuid
language plpgsql set search_path = public as $$
declare new_id uuid;
begin
  -- Locks the account row so two quick saves cannot take the same version number.
  perform 1 from caregiver_account a join care_recipient r on r.account_id = a.id
    where r.id = recipient for update of a;
  update care_profile_version set is_current = false where care_recipient_id = recipient and is_current;
  insert into care_profile_version (
    care_recipient_id, version_no, schema_version, is_current, postcode, max_distance_km, budget_amount,
    budget_unit, budget_band, schedule_pref, dementia_stage, age_band, residency_status, income_band,
    diagnosis_status, referral_status, oku_card, any_language, input_modes)
  select recipient,
    (select coalesce(max(version_no), 0) + 1 from care_profile_version where care_recipient_id = recipient),
    answers ->> 'schema_version', true, f.*
  from profile_fields(answers) f
  returning id into new_id;
  perform profile_children(new_id, answers);
  return new_id;
end $$;

-- The answers as the API and the engine know them (contracts/fixtures/example_profile.json).
-- Lists come back in code order.
create function profile_answers(version_id uuid) returns jsonb
language sql stable set search_path = public as $$
  select jsonb_strip_nulls(jsonb_build_object(
    'schema_version', v.schema_version,
    'area', jsonb_build_object('postcode', v.postcode),
    'distance_limit_km', coalesce(to_jsonb(v.max_distance_km::int), '"ANY"'),
    'categories_sought', coalesce((select jsonb_agg(t.category_code order by t.category_code)
                                   from profile_service_type t where t.profile_version_id = v.id), '[]'),
    'budget_band', v.budget_band,
    'schedule_slots', to_jsonb(v.schedule_pref),
    'age_band', v.age_band,
    'languages', coalesce((select jsonb_agg(l.language_code order by l.language_code)
                           from profile_language l where l.profile_version_id = v.id), '[]')
                 || case when v.any_language then '["ANY"]'::jsonb else '[]' end,
    'diagnosis_status', v.diagnosis_status,
    'referral_status', v.referral_status,
    'stage', v.dementia_stage,
    'citizenship', v.residency_status,
    'oku_status', v.oku_card,
    'income_band', v.income_band,
    'input_modes', v.input_modes
  ) || coalesce((select jsonb_object_agg(n.need_code, n.value) from profile_need n
                 where n.profile_version_id = v.id), '{}'))
  from care_profile_version v where v.id = version_id
$$;

-- Move the saved answers.
update care_profile_version v set (
    postcode, max_distance_km, budget_amount, budget_unit, budget_band, schedule_pref, dementia_stage,
    age_band, residency_status, income_band, diagnosis_status, referral_status, oku_card, any_language,
    input_modes) = (select f.* from profile_fields(v.matching_profile) f);
select profile_children(id, matching_profile) from care_profile_version;

-- Stop here, and keep the old column, if any saved answer would come back different.
-- These read the same in the API (api/app/domain/profile.py), so they do not count as different:
-- a field left out and its default, an optional answer left out and null, and a service type or
-- language listed twice.
do $$
declare r record; k text; a jsonb; b jsonb;
begin
  for r in
    select id, profile_answers(id) as new,
      '{"schema_version": "1.0", "schedule_slots": [], "input_modes": {}}'::jsonb || (matching_profile - array(
        select f from unnest(array['caregiver_break', 'can_escort', 'referral_status', 'stage']) f
        where matching_profile -> f = 'null')) as old
    from care_profile_version
  loop
    if (select array_agg(x order by x) from jsonb_object_keys(r.old) x)
       is distinct from (select array_agg(x order by x) from jsonb_object_keys(r.new) x) then
      raise exception 'profile %: fields would change from % to %', r.id, r.old, r.new;
    end if;
    for k in select jsonb_object_keys(r.old) loop
      a := r.old -> k;
      b := r.new -> k;
      if jsonb_typeof(a) = 'array' then
        a := (select coalesce(jsonb_agg(e order by e), '[]') from jsonb_array_elements(a) e);
        b := (select coalesce(jsonb_agg(e order by e), '[]') from jsonb_array_elements(b) e);
      end if;
      if k in ('categories_sought', 'languages') then
        a := (select coalesce(jsonb_agg(distinct e), '[]') from jsonb_array_elements(a) e);
        b := (select coalesce(jsonb_agg(distinct e), '[]') from jsonb_array_elements(b) e);
      end if;
      if a is distinct from b then
        raise exception 'profile %: % would change from % to %', r.id, k, r.old -> k, r.new -> k;
      end if;
    end loop;
  end loop;
end $$;

alter table care_profile_version drop column matching_profile;
alter table care_profile_version drop column user_id; -- also drops its unique key and index
alter table care_profile_version alter column postcode set not null;
create unique index one_current_profile on care_profile_version (care_recipient_id) where is_current;

-- 4.4 Directory and reference ------------------------------------------------

alter table provider
  add column stable_id text unique,
  add column updated_at timestamptz not null default now();

alter table service rename column status to availability;
alter table service drop constraint service_status_check;
alter table service add constraint service_availability_check
  check (availability in ('draft', 'active', 'retired'));
alter table service rename column step_free to wheelchair_access;
alter table service
  add column stable_id text unique,
  add column description_ms text not null default '',
  add column postcode char(5) references postcode_area,
  add column delivery_mode text not null default 'unknown'
    check (delivery_mode in ('centre', 'home', 'both', 'unknown')),
  add column coverage_radius_km numeric(5, 1) check (coverage_radius_km > 0),
  add column cost_min numeric(10, 2),
  add column cost_max numeric(10, 2),
  add column cost_unit text not null default 'unknown'
    check (cost_unit in ('per_month', 'per_day', 'per_session', 'per_item', 'free', 'unknown')),
  add column subsidy_accepted boolean not null default false,
  add column opening_hours jsonb,
  add column phone text,
  add column whatsapp text,
  add column updated_at timestamptz not null default now();
-- Figure 4.9: a coverage radius only for services that come to the home.
alter table service add constraint service_coverage_radius_check
  check (coverage_radius_km is null or delivery_mode in ('home', 'both'));

update service set delivery_mode = case when home_based then 'home' else 'centre' end;
alter table service drop column home_based;

update service s set cost_min = c.amount_min, cost_max = c.amount_max, cost_unit = c.unit,
  subsidy_accepted = c.subsidy_accepted
from service_cost c where c.service_id = s.id;
drop table service_cost;

-- A date was enough, but the figure keeps the time. Midnight in Malaysia.
alter table service alter column last_verified_at type timestamptz
  using last_verified_at::timestamp at time zone 'Asia/Kuala_Lumpur';

-- The postcode in the address, when it is one we know.
update service s set postcode = m.code
from (select id, (regexp_match(address, '\m(\d{5})\M'))[1] as code from service) m
where m.id = s.id and exists (select 1 from postcode_area p where p.postcode = m.code);

alter table service add constraint service_category_code_fkey
  foreign key (category_code) references service_category;
alter table service_language add constraint service_language_language_code_fkey
  foreign key (language_code) references language;

alter table service_eligibility_rule rename to eligibility_rule;
alter table eligibility_rule add column is_mandatory boolean not null default true;
-- operator 'unknown' means a rule exists but its details are not confirmed.
alter table eligibility_rule add column data_status text
  generated always as (case when operator = 'unknown' then 'unknown' else 'known' end) stored;

create table curator (
  id uuid primary key references auth.users on delete cascade,
  display_name text not null,
  is_active boolean not null default true,
  provisioned_at timestamptz not null default now()
);

create table service_verification (
  id uuid primary key default gen_random_uuid(),
  service_id uuid not null references service on delete cascade,
  curator_id uuid not null references curator,
  source_url text not null,
  source_type text not null,
  verified_at timestamptz not null default now(),
  note text not null default ''
);
create index on service_verification (service_id, verified_at desc);

create table import_batch (
  id uuid primary key default gen_random_uuid(),
  curator_id uuid not null references curator,
  file_name text not null,
  status text not null default 'received' check (status in ('received', 'rejected', 'completed', 'failed')),
  accepted integer not null default 0,
  rejected integer not null default 0,
  skipped integer not null default 0,
  created_at timestamptz not null default now(),
  finished_at timestamptz
);

create table import_row_error (
  id uuid primary key default gen_random_uuid(),
  batch_id uuid not null references import_batch on delete cascade,
  row_number integer not null,
  field text not null,
  reason_code text not null,
  raw_value text
);

create table audit_change (
  id uuid primary key default gen_random_uuid(),
  curator_id uuid not null references curator,
  import_batch_id uuid references import_batch,
  entity_type text not null,
  entity_id uuid not null,
  field text not null,
  old_value jsonb,
  new_value jsonb,
  changed_at timestamptz not null default now()
);
create index on audit_change (entity_type, entity_id, changed_at desc);

-- 4.3 Recommendation results -------------------------------------------------

alter table recommendation_run drop constraint recommendation_run_config_version_fkey;
alter table ranking_config rename to ranking_config_version;
alter table ranking_config_version rename column version to version_no;
alter table ranking_config_version rename column parameters to params;
alter table ranking_config_version drop constraint ranking_config_pkey;
alter table ranking_config_version add column id uuid not null default gen_random_uuid() primary key;
alter table ranking_config_version add constraint ranking_config_version_version_no_key unique (version_no);
alter table ranking_config_version
  add column algorithm_version text,
  add column client_approved_at timestamptz;

alter table recommendation_run rename column user_id to account_id;
alter table recommendation_run add column config_version_id uuid references ranking_config_version;
update recommendation_run r set config_version_id = c.id
from ranking_config_version c where c.version_no = r.config_version;
alter table recommendation_run alter column config_version_id set not null;
alter table recommendation_run drop column config_version;
alter table recommendation_run
  add column relaxation jsonb not null default '{}',
  add column suggested_categories jsonb not null default '[]';
update recommendation_run set
  relaxation = jsonb_build_object(
    'relaxed_distance_km', snapshot -> 'relaxed_distance_km',
    'options', coalesce(snapshot -> 'result' -> 'relaxation_options', '[]')),
  suggested_categories = coalesce(snapshot -> 'result' -> 'suggested_categories', '[]');

alter table recommendation_item drop constraint recommendation_item_pkey;
alter table recommendation_item add column id uuid not null default gen_random_uuid() primary key;
alter table recommendation_item add constraint recommendation_item_run_id_service_id_key unique (run_id, service_id);
alter table recommendation_item rename column "group" to result_group;
alter table recommendation_item alter column rank type smallint;
alter table recommendation_item
  add column service_snapshot jsonb,
  add column distance_km numeric(6, 1),
  add column score numeric(5, 4),
  add column score_breakdown jsonb,
  add column home_boost numeric(5, 4);
-- base and display keep the exact numbers the caregiver saw.
update recommendation_item i set
  service_snapshot = e -> 'service',
  distance_km = (e ->> 'distance_km')::numeric,
  score = round((i.base_score + i.boost)::numeric, 4),
  home_boost = round(i.boost::numeric, 4),
  score_breakdown = jsonb_build_object('criteria', i.criterion_scores, 'base', i.base_score,
                                       'display', e -> 'display_score')
from recommendation_run r,
     jsonb_array_elements(coalesce(r.snapshot -> 'result' -> 'confirmed', '[]')
                          || coalesce(r.snapshot -> 'result' -> 'unconfirmed', '[]')) e
where r.id = i.run_id and e ->> 'service_id' = i.service_id::text;

create table item_reason (
  id uuid primary key default gen_random_uuid(),
  item_id uuid not null references recommendation_item on delete cascade,
  position smallint not null,
  reason_code text not null references reason_code,
  kind text not null check (kind in ('matched', 'unmet', 'unknown', 'boost', 'relaxed', 'ask', 'info')),
  params jsonb not null default '{}',
  unique (item_id, position)
);
insert into item_reason (item_id, position, reason_code, kind, params)
select i.id, e.n - 1, e.r ->> 'code', c.kind, coalesce(e.r -> 'params', '{}')
from recommendation_item i
cross join lateral jsonb_array_elements(i.reasons) with ordinality as e(r, n)
join reason_code c on c.code = e.r ->> 'code';

do $$
begin
  if exists (select 1 from recommendation_item where service_snapshot is null or score_breakdown is null) then
    raise exception 'a saved result item was not found in its run snapshot';
  end if;
  if (select count(*) from item_reason)
     <> (select coalesce(sum(jsonb_array_length(reasons)), 0) from recommendation_item) then
    raise exception 'a saved reason has a code that is not in reason_code';
  end if;
end $$;

alter table recommendation_item
  alter column service_snapshot set not null,
  alter column score set not null,
  alter column score_breakdown set not null,
  alter column home_boost set not null,
  drop column base_score,
  drop column boost,
  drop column criterion_scores,
  drop column reasons;
alter table recommendation_run drop column snapshot;

alter table run_concern add column boost_applied numeric(5, 4);

create table shortlist_item (
  account_id uuid not null references caregiver_account on delete cascade,
  service_id uuid not null references service on delete cascade,
  added_at timestamptz not null default now(),
  primary key (account_id, service_id)
);

create table feedback (
  id uuid primary key default gen_random_uuid(),
  item_id uuid not null references recommendation_item on delete cascade,
  account_id uuid not null references caregiver_account on delete cascade,
  rating text not null check (rating in ('useful', 'not_useful')),
  reason_code text,
  created_at timestamptz not null default now()
);

-- 4.5 Home assessment and home profile ---------------------------------------

alter table home_profile rename column user_id to account_id;
alter table home_profile add column created_at timestamptz not null default now();

-- Rooms, assessments and concerns belong to the caregiver through their home profile.
alter table room drop column user_id;
alter table room rename column home_id to home_profile_id;
alter table room alter column last_assessed_at drop default;
alter table room
  add column label text,
  add column last_reconfirmed_at timestamptz,
  add column state_updated_at timestamptz not null default now();

alter table assessment drop column user_id;
alter table assessment rename column created_at to submitted_at;
alter table assessment alter column model_version drop not null;
alter table assessment
  add column idempotency_key text unique,
  add column capture_mode text not null default 'photo' check (capture_mode in ('photo', 'video', 'depth')),
  add column attempt_count smallint not null default 0,
  add column failure_reason text,
  add column missing_steps text[] not null default '{}',
  add column finished_at timestamptz;

-- Photos are uploaded first and the assessment is submitted after (decision 1).
alter table media_asset rename to media_upload;
alter table media_upload rename column retention_until to expires_at;
alter table media_upload add column room_id uuid references room on delete cascade;
update media_upload m set room_id = a.room_id from assessment a where a.id = m.assessment_id;
alter table media_upload alter column room_id set not null;
alter table media_upload alter column assessment_id drop not null;
alter table media_upload drop constraint media_asset_assessment_id_fkey;
alter table media_upload add constraint media_upload_assessment_id_fkey
  foreign key (assessment_id) references assessment on delete set null;
alter table media_upload
  add column media_type text not null default 'photo' check (media_type in ('photo', 'video')),
  add column quality_status text,
  add column uploaded_at timestamptz not null default now();

create table derived_media (
  id uuid primary key default gen_random_uuid(),
  assessment_id uuid not null references assessment on delete cascade,
  media_upload_id uuid not null references media_upload on delete cascade,
  kind text not null check (kind in ('overlay', 'depth', '3d_preview')),
  storage_path text not null,
  expires_at timestamptz not null
);

alter table concern drop column user_id;
-- A concern reported by hand has no assessment (decision 3).
alter table concern alter column assessment_id drop not null;
alter table concern rename column concern_code to hazard_code;
alter table concern add constraint concern_hazard_code_fkey foreign key (hazard_code) references hazard_class;
alter table concern add constraint concern_severity_check check (severity in ('low', 'medium', 'high'));
alter table concern
  add column rule_code text references hazard_rule,
  add column reason_code text,
  add column last_confirmed_at timestamptz,
  add column resolved_at timestamptz,
  add column updated_at timestamptz not null default now();

create table concern_event (
  id uuid primary key default gen_random_uuid(),
  concern_id uuid not null references concern on delete cascade,
  from_status text,
  to_status text not null,
  actor text not null check (actor in ('caregiver', 'system')),
  created_at timestamptz not null default now()
);

create table measurement (
  id uuid primary key default gen_random_uuid(),
  assessment_id uuid not null references assessment on delete cascade,
  kind text not null check (kind in ('doorway_width')),
  value_cm numeric(6, 1) not null,
  uncertainty_cm numeric(5, 1),
  scale_method text
);

create table fix (
  id uuid primary key default gen_random_uuid(),
  concern_id uuid not null references concern on delete cascade,
  advice_code text not null,
  status text not null default 'suggested' check (status in ('suggested', 'done')),
  done_at timestamptz
);

alter table detection rename column class to object_class;
alter table detection rename column box to region;
alter table detection alter column confidence type numeric(4, 3);
alter table detection add column media_upload_id uuid references media_upload on delete cascade;

commit;
