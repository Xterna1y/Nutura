-- The Google place a photo may be shown from. Google allows keeping this id, but not the photo itself.
-- Null means no place was matched, so no photo is shown. Safe to run again.

alter table service add column if not exists google_place_id text;
