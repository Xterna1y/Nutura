-- Uses the same names as 0004 for who checked a fact. Only databases that ran 0004 before 26 December 2026
-- have another name. Run it together with the new recheck code. Safe to run again.

begin;

alter table service_fact drop constraint if exists service_fact_checked_by_check;
update service_fact set checked_by = 'assistant' where checked_by not in ('engine', 'person');
alter table service_fact add constraint service_fact_checked_by_check
  check (checked_by in ('engine', 'assistant', 'person'));

commit;
