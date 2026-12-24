-- Unverified services are now shown, under "To check" with a "Not verified" label.
-- Changes who can read a row. No table or column changes. Safe to run again.

drop policy if exists read_listed on service;
create policy read_listed on service for select to authenticated
  using (status = 'active' and verification_status in ('verified', 'unverified'));
