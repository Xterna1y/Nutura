-- Stores "nobody checked" as unknown instead of no.
-- Apply it together with the API code of the same version: older code reads subsidy_accepted as true or
-- false. Load the seed files of the same version after it, not before.
-- Safe to run again: the existing rows are changed only the first time.

begin;

do $$
begin
  if (select data_type from information_schema.columns
      where table_schema = 'public' and table_name = 'service' and column_name = 'subsidy_accepted')
     = 'boolean' then
    -- Blank was stored as false, and no source ever said no. So false means unknown.
    alter table service
      alter column subsidy_accepted drop default,
      alter column subsidy_accepted drop not null, -- the type has both, as for the other flags
      alter column subsidy_accepted type tri_state
        using (case when subsidy_accepted then 'yes' else 'unknown' end)::tri_state;

    -- 0009 marked every draft that was not a home service as a centre, but nobody had said so.
    update service set delivery_mode = 'unknown' where availability = 'draft' and delivery_mode = 'centre';
  end if;
end $$;

-- Also in 0008, for new databases.
insert into reason_code (code, kind, description) values
  ('UNKNOWN_SUBSIDY', 'unknown', 'Not free, so ask if a subsidy is available')
  on conflict (code) do update set kind = excluded.kind, description = excluded.description;

commit;
