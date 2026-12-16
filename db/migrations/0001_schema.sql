-- NUTURA demo schema (handover section 9). Run before 0002_rls.sql.

create extension if not exists postgis;

-- Account and profile --------------------------------------------------------

create table caregiver_account (
  user_id uuid primary key references auth.users (id) on delete cascade,
  language text not null default 'en' check (language in ('en', 'ms')),
  created_at timestamptz not null default now()
);

create table consent_record (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references caregiver_account on delete cascade,
  purpose text not null check (purpose in ('general', 'home_photo')),
  notice_version text not null,
  granted_at timestamptz not null default now(),
  withdrawn_at timestamptz
);
create unique index one_active_consent on consent_record (user_id, purpose) where withdrawn_at is null;

create table profile_version (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references caregiver_account on delete cascade,
  version_no int not null,
  schema_version text not null,
  matching_profile jsonb not null,
  is_current boolean not null,
  created_at timestamptz not null default now(),
  unique (user_id, version_no)
);
create unique index one_current_profile on profile_version (user_id) where is_current;

-- Directory ------------------------------------------------------------------

create domain tri_state as text default 'unknown' not null check (value in ('yes', 'no', 'unknown'));

create table postcode_centroid (
  postcode text primary key check (postcode ~ '^\d{5}$'),
  area_code text not null,
  area_name text not null,
  geom geography (point, 4326) not null
);

create table provider (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  phone text,
  whatsapp text,
  website text
);

create table service (
  id uuid primary key default gen_random_uuid(),
  provider_id uuid not null references provider,
  category_code text not null,
  also_provides text[] not null default '{}',
  name_en text not null,
  name_ms text not null,
  description_en text not null default '',
  area_name text not null default '',
  location geography (point, 4326) not null,
  home_based boolean not null default false,
  step_free tri_state,
  transport tri_state,
  nursing_care tri_state,
  dementia_trained tri_state,
  secure_environment tri_state,
  personal_care tri_state,
  stages_served text[],
  status text not null default 'active' check (status in ('active', 'retired')),
  verification_status text not null default 'unverified'
    check (verification_status in ('unverified', 'verified', 'stale')),
  last_verified_at date,
  source_type text not null,
  source_url text,
  is_demo boolean not null default false,
  check (verification_status <> 'verified' or last_verified_at is not null)
);
create index service_location on service using gist (location);

create table service_language (
  service_id uuid not null references service on delete cascade,
  language_code text not null,
  primary key (service_id, language_code)
);

create table service_schedule (
  service_id uuid not null references service on delete cascade,
  slot_code text not null,
  primary key (service_id, slot_code)
);

create table service_cost (
  service_id uuid primary key references service on delete cascade,
  amount_min numeric(10, 2),
  amount_max numeric(10, 2),
  unit text not null default 'unknown'
    check (unit in ('per_month', 'per_day', 'per_session', 'per_item', 'free', 'unknown')),
  subsidy_accepted boolean not null default false
);

create table service_eligibility_rule (
  id uuid primary key default gen_random_uuid(),
  service_id uuid not null references service on delete cascade,
  attribute text not null
    check (attribute in ('age', 'citizenship', 'income', 'oku', 'diagnosis', 'referral')),
  -- 'unknown' means a rule exists but its details are not confirmed, so the service goes to "To check".
  operator text not null check (operator in ('in', 'gte', 'lte', 'unknown')),
  value jsonb not null default '[]'
);
create index on service_eligibility_rule (service_id);

create table service_coverage_area (
  service_id uuid not null references service on delete cascade,
  area_code text not null,
  primary key (service_id, area_code)
);

-- Home (Module B) ------------------------------------------------------------

create table home_profile (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null unique references caregiver_account on delete cascade
);

create table room (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references caregiver_account on delete cascade,
  home_id uuid not null references home_profile on delete cascade,
  room_type text not null,
  state text not null default 'not_assessed' check (state in ('not_assessed', 'fresh', 'stale')),
  last_assessed_at timestamptz default now(),
  unique (home_id, room_type)
);

create table assessment (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references caregiver_account on delete cascade,
  room_id uuid not null references room on delete cascade,
  status text not null check (status in ('queued', 'processing', 'completed', 'partial', 'failed')),
  model_version text not null,
  created_at timestamptz not null default now()
);

create table media_asset (
  id uuid primary key default gen_random_uuid(),
  assessment_id uuid not null references assessment on delete cascade,
  storage_path text not null,
  retention_until timestamptz not null
);

create table concern (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references caregiver_account on delete cascade,
  room_id uuid not null references room on delete cascade,
  assessment_id uuid not null references assessment on delete cascade,
  concern_code text not null,
  source text not null check (source in ('ai', 'manual')),
  severity text,
  status text not null check (status in ('potential', 'confirmed', 'dismissed', 'resolved', 'expired'))
);

create table detection (
  id uuid primary key default gen_random_uuid(),
  assessment_id uuid not null references assessment on delete cascade,
  class text not null,
  confidence real not null,
  box jsonb not null,
  concern_id uuid references concern on delete set null
);

-- Recommendations ------------------------------------------------------------

create table ranking_config (
  version int primary key,
  weights jsonb not null,
  parameters jsonb not null,
  is_active boolean not null default false
);
create unique index one_active_config on ranking_config (is_active) where is_active;

create table recommendation_run (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references caregiver_account on delete cascade,
  profile_version_id uuid not null references profile_version on delete cascade,
  config_version int not null references ranking_config,
  algorithm_version text not null,
  approved_categories text[] not null,
  status text not null default 'current' check (status in ('current', 'outdated')),
  snapshot jsonb not null,
  created_at timestamptz not null default now()
);
create index on recommendation_run (user_id, created_at desc);

create table recommendation_item (
  run_id uuid not null references recommendation_run on delete cascade,
  service_id uuid not null references service,
  "group" text not null check ("group" in ('confirmed', 'unconfirmed')),
  rank int not null,
  base_score double precision not null,
  boost double precision not null,
  criterion_scores jsonb not null,
  reasons jsonb not null,
  primary key (run_id, service_id)
);

create table run_concern (
  run_id uuid not null references recommendation_run on delete cascade,
  concern_id uuid not null references concern on delete cascade,
  primary key (run_id, concern_id)
);
