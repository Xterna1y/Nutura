-- Pictures of a place, as a list of {url, page_url, shows}. Each one stays on the provider's own website.
-- We keep only its address, and the app credits the site. Filled from db/seed/service_photos.json by
-- python -m recheck photos. Safe to run again.

alter table service add column if not exists photos jsonb not null default '[]'
  check (jsonb_typeof(photos) = 'array');
