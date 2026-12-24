-- Caregivers can read places found on an official register before anyone has verified them,
-- once the place has a description.
-- The app lists them apart from the matches, as "not verified, call to check".
-- Changes who can read a row. No table or column changes. Safe to run again.

begin;

drop policy if exists read_listed on service;
create policy read_listed on service for select to authenticated
  using ((availability = 'active' and verification_status = 'verified')
    or (availability = 'draft' and source_type = 'official_register' and description_en <> ''));

commit;
