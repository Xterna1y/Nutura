-- Places found by `python -m recheck` wait here as drafts until a person approves them.
-- The read policy on service needs status = 'active', so caregivers never see a draft.
-- Safe to run again.

alter table service drop constraint if exists service_status_check;
alter table service add constraint service_status_check check (status in ('draft', 'active', 'retired'));
alter table service add column if not exists address text;
-- {"facebook": "https://...", "instagram": "https://..."}
alter table provider add column if not exists social_links jsonb not null default '{}';

-- Where each piece of information came from. Internal: no grants, so the app cannot read it.
create table if not exists service_fact (
  service_id uuid not null references service on delete cascade,
  field text not null,
  value text not null default '',
  source_url text not null default '',
  quote text not null default '',
  outcome text not null check (outcome in ('found', 'supported', 'conflict', 'not_stated', 'unchecked')),
  checked_by text not null check (checked_by in ('engine', 'assistant', 'person')),
  checked_at timestamptz not null default now(),
  primary key (service_id, field, source_url, checked_by)
);
alter table service_fact enable row level security;
revoke all on service_fact from anon, authenticated;
