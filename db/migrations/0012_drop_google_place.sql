-- The app no longer uses Google photos. Run this only after every running API has the code from 0011,
-- because older code still reads this column. Safe to run again.

alter table service drop column if exists google_place_id;
