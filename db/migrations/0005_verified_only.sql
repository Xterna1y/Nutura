-- Only verified services reach caregivers again. Undoes 0003, which also showed unverified ones.
-- Changes who can read a row. No table or column changes. Safe to run again.

drop policy if exists read_listed on service;
create policy read_listed on service for select to authenticated
  using (status = 'active' and verification_status = 'verified');
