-- Code tables from Figures 4.4 and 4.5. 0008 fills them from contracts/codes, and 0009 links
-- the other tables to them. Safe to run again.

create table if not exists service_category (
  code text primary key,
  name_en text not null,
  name_ms text not null
);

create table if not exists language (
  code text primary key, -- MALAY, CANTONESE: long enough for any language (decision 20)
  name_en text not null,
  name_ms text not null
);

-- Explanation sentences live in the app's language files (decision 8). description is for people
-- reading the database.
create table if not exists reason_code (
  code text primary key,
  kind text not null check (kind in ('matched', 'unmet', 'unknown', 'boost', 'relaxed', 'ask', 'info')),
  description text not null default ''
);

create table if not exists hazard_class (
  code text primary key,
  name_en text not null,
  name_ms text not null,
  found_by text not null check (found_by in ('detector', 'rule', 'manual')),
  client_validated boolean not null default false
);

create table if not exists hazard_rule (
  code text primary key,
  hazard_code text not null references hazard_class,
  context_condition text not null,
  severity text check (severity in ('low', 'medium', 'high')),
  needs_measurement boolean not null default false
);

-- The only place a hazard is linked to service types (decision 7).
create table if not exists hazard_category_map (
  hazard_code text not null references hazard_class on delete cascade,
  category_code text not null references service_category on delete cascade,
  link_type text not null check (link_type in ('primary', 'related')),
  primary key (hazard_code, category_code)
);

-- Care situations from onboarding and the service types they suggest (decision 18).
create table if not exists need_category_map (
  situation_code text not null,
  category_code text not null references service_category on delete cascade,
  link_type text not null check (link_type in ('primary', 'related')),
  primary key (situation_code, category_code)
);
