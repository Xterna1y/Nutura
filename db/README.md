# The database

NUTURA keeps everything in one PostgreSQL database with PostGIS, hosted on Supabase. This page is for whoever looks after it next. Run every command from the repo folder, in Bash (on Windows, Git Bash), with the Python in `api/.venv` active.

Commands that use `$DATABASE_URL` need it set first. It is in `api/.env`, and Supabase shows it under Connect > Session pooler. Never commit it or paste it in a chat.

```bash
export DATABASE_URL="$(grep '^DATABASE_URL=' api/.env | cut -d= -f2-)"
```

## What is here

| Path | What it is |
|---|---|
| `migrations/` | The tables and access rules, numbered. Run them in order. Never edit one that is already live |
| `migrations/0008_reference_data.sql` | Code tables, generated from `contracts/codes`. The one migration that changes later |
| `seed/seed_base.sql` | Postcodes and the ranking weights. Every database needs it |
| `seed/seed_real.sql` | The 20 real services: 15 verified, 5 on hold and hidden |
| `seed/seed.sql` | 24 made-up services, for test databases only |
| `seed/*.csv`, `seed/service_photos.json` | What the seed files are generated from. Edit these, not the SQL |
| `seed/services_real_sources.md` | Why each real service was approved or put on hold |
| `local/supabase_shim.sql` | Imitates the parts of Supabase the tests need. Never run it on Supabase |

`scripts/build_seed.py` writes 0008 and the three seed files. `recheck/` finds and checks services ([recheck/README.md](../recheck/README.md)).

## The tables

There are 45. [docs/schema_vs_diagrams.md](../docs/schema_vs_diagrams.md) explains how they relate to the report's figures.

**Account and answers**

| Table | One row is |
|---|---|
| `caregiver_account` | a person who signed in. Its id is their Supabase user id |
| `consent_record` | one consent given, and when it was withdrawn |
| `profile_draft` | unfinished answers. No endpoint uses it yet |
| `care_recipient` | the person being cared for, one per caregiver |
| `care_profile_version` | one saved set of answers. Changing answers adds a version |
| `profile_need`, `profile_service_type`, `profile_language` | one care need, wanted service type or language in a version |

**Directory**

| Table | One row is |
|---|---|
| `provider` | an organisation and its contacts |
| `service` | one service: type, place, cost, what it offers, its state and when it was checked |
| `service_language`, `service_schedule`, `service_coverage_area` | one language, time slot or area of a service |
| `eligibility_rule` | one condition, such as an income group |
| `service_fact` | where a fact about a service came from, with a quote. Internal |

**Codes and settings**

| Table | One row is |
|---|---|
| `postcode_area` | a Klang Valley postcode and its centre point |
| `service_category`, `language`, `reason_code`, `hazard_class` | one code |
| `need_category_map`, `hazard_category_map` | a care situation or hazard and a service type it points to |
| `hazard_rule` | a room rule. Empty for now |
| `ranking_config_version` | one set of ranking weights. Exactly one is active |

**Results**

| Table | One row is |
|---|---|
| `recommendation_run` | one set of results. A caregiver has at most one `current` |
| `recommendation_item`, `item_reason` | one service in a result as it looked then, and one reason for it |
| `run_concern` | a home concern the result took into account |
| `shortlist_item`, `feedback` | a saved service or a rating. No endpoint uses them yet |

**Home check**

| Table | One row is |
|---|---|
| `home_profile`, `room` | a caregiver's home and its rooms |
| `assessment`, `detection` | one check of a room, and one object found in it |
| `concern`, `concern_event` | a possible hazard, and each change of its status |
| `media_upload`, `derived_media`, `measurement`, `fix` | for stored photos, measurements and advice, which are not built yet |

**Curator console** (not built, so empty): `curator`, `service_verification`, `import_batch`, `import_row_error`, `audit_change`.

## Who can see what

- Every table has row-level security on. The API runs each request as the role `authenticated` with the caregiver's id, so the rules in `0010_rls.sql` and `0013_protect_history.sql` apply to it too.
- Not signed in (role `anon`): nothing.
- A caregiver reads and adds only their own rows. Saved answers, results and past consents cannot be rewritten.
- A caregiver reads a service only if it has `availability = 'active'` and `verification_status = 'verified'`, or if it is a draft from an official register (0016). They cannot change the directory.
- The curator tables and `service_fact` are closed to caregivers.
- The `postgres` user in `DATABASE_URL`, the SQL Editor and the secret key skip all of this. Keep them private.

## Set up a new Supabase project

1. In the SQL Editor, or with `psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f <file>`, run every file in `db/migrations` in number order. Stop if one fails.
2. Run `db/seed/seed_base.sql`, then `db/seed/seed_real.sql`. Do not run `seed.sql`.
3. Run the check script below.
4. Finish the sign-in and `.env` steps in the [main README](../README.md#connect-supabase).

## Set up a test database and run the tests

With Docker, this makes the same database as CI:

```bash
docker run -d --name nutura-db -e POSTGRES_PASSWORD=test -p 5432:5432 postgis/postgis:16-3.4
# wait until it has started, about 10 seconds
for f in db/local/supabase_shim.sql db/migrations/*.sql db/seed/seed_base.sql db/seed/seed.sql; do
  docker exec -i nutura-db psql -U postgres -v ON_ERROR_STOP=1 -q < "$f" || break
done
cd api
TEST_DATABASE_URL=postgresql://postgres:test@localhost:5432/postgres pytest -q
```

To start again, run `docker rm -f nutura-db` and repeat. Without `TEST_DATABASE_URL` the database tests are skipped. Never point it at Supabase, because the tests write to it.

## Check a database

```bash
python scripts/check_database.py --env-file api/.env
```

It only reads, and it is safe on the live database. Without `--env-file` it uses the `DATABASE_URL` variable. It checks the tables, the access rules, the visible services and which of the newer migrations are in. `PROBLEM` lines need fixing, and it then exits with 1. `INFO` lines are for you to know. It never prints the address, the password or caregivers' data.

## Bring the live database up to date

Live Supabase has every migration up to 0015, since 25 December 2026. It needs the API code from the same version or newer: the first version of the API cannot read it.

The last four, for a database that is still on 0011:

| File | What it does |
|---|---|
| `0012_drop_google_place.sql` | Removes a column that only older API code reads |
| `0013_protect_history.sql` | Stops saved answers, results and consents being rewritten, and allows one current result per caregiver |
| `0014_unknown_stays_unknown.sql` | Changes `subsidy_accepted` from true/false to yes/no/unknown. Old API code cannot read it, so it must go together with the new API code |
| `0015_fact_checkers.sql` | Renames who checked a fact in `service_fact`, to match the new `recheck` code |

To add migrations to a live database:

1. Back up (next section).
2. Stop the API.
3. Run the missing files in number order. Each of these four is applied completely or not at all, so if one fails, nothing from it was saved. Fix the cause before going on.
4. Start the API from the new code.
5. Run the check script. It should say that 0012, 0013, 0014 and 0016 seem applied, and show no `PROBLEM`.
6. Sign in to the app, answer the questions and get results.

`0016_places_to_call.sql` is not on live Supabase yet. It lets the app read drafts from official registers and changes no data. Code from before it still works after it, and until it is applied the app lists no places to call.

Load the seed files only after 0014, never before.

Since 0014, all 163 drafts have an unknown delivery mode, because no source said whether they are centres or come to the home. State it when you approve one (see "Approve a draft").

## Back up and restore

You need `pg_dump` of the same major version as the server, or newer.

```bash
pg_dump "$DATABASE_URL" --schema=public --format=custom --file=nutura.dump
```

The file holds caregivers' answers. Keep it outside the repo, share it with nobody and delete it when you no longer need it. It does not hold the sign-in accounts, which Supabase keeps in its `auth` schema.

To put the same database back as it was, stop the API and run this. **Everything saved since the backup is lost.**

```bash
pg_restore --list nutura.dump | grep -vE " (SCHEMA|DEFAULT ACL) " > keep.list
pg_restore --clean --if-exists --use-list=keep.list --file=restore.sql nutura.dump
psql "$DATABASE_URL" --single-transaction -v ON_ERROR_STOP=1 -c 'do $$ declare p text; begin
  for p in select format($f$%I on %I$f$, policyname, tablename) from pg_policies where schemaname = $f$public$f$
  loop execute $f$drop policy $f$ || p; end loop; end $$' -f restore.sql
python scripts/check_database.py --env-file api/.env
```

The first part removes the current access rules, because newer ones would block the restore. The backup brings its own. It all happens in one step, so a failed restore changes nothing. `restore.sql` holds the same private data, so delete it too. Then run the API code that matches the restored migrations.

This was tried on a local PostgreSQL (0011, updated to 0014, then restored), not on Supabase. Two limits:

- It fails if someone in the backup has since been deleted from Supabase Auth.
- Restoring into a different project also needs the same users in `auth.users`. That has not been tried.

## Look after the services

### Add or change a service

1. Edit `db/seed/services_real.csv`. Leave a field blank if no source states it. Never guess. Give `source_url` and, for a verified row, `last_verified_at`.
2. Never change a row's `key`, because the service's id comes from it. A new key makes a new service.
3. Run `python scripts/build_seed.py`, then `pytest` in `api`. The tests count the real services, so a new row means updating the numbers in `test_real_services.py` and `test_postgres.py`.
4. For a new service, add its pages to `recheck/sources.csv` so it gets rechecked.
5. Run `db/seed/seed_real.sql` on the database, then the check script.

Running `seed_real.sql` again is safe for saved results. It keeps a service retired if you retired it in the database, and between two checks of a verified service it keeps the newer one. A service the file marks `unverified` is hidden, even if you verified it in the database, so record that check in the CSV too. Everything else about the 20 services goes back to what the file says, so make lasting changes in the CSV. It never removes a service, so taking a row out of the CSV does not hide it. Retire it instead.

Photos are in `service_photos.json`. After changing them, run `build_seed.py` and `python -m recheck photos` ([recheck/README.md](../recheck/README.md)).

### Retire or re-verify a service

Do not delete a service, because saved results point at it. Find its id, then use the id:

```sql
select id, name_en, availability, verification_status, last_verified_at from service where name_en ilike '%clinic%';

-- Hide it for good.
update service set availability = 'retired', updated_at = now() where id = '...';

-- Hide it until someone has checked it.
update service set verification_status = 'stale', updated_at = now() where id = '...';

-- You checked its public pages today and everything is still right.
update service set verification_status = 'verified', last_verified_at = now(), updated_at = now() where id = '...';
```

A service gets no matches once its check is more than 6 months old (`stale_months` in `ranking_config.json`). The 15 verified ones were checked on 24 December 2026, so check them again before 24 June 2027.

### Approve a draft

163 places from public registers wait as drafts. The app never matches them. It lists the ones with a phone number and a description under "More places nearby to call", marked not verified. To hide one, set `availability = 'retired'`. `python -m recheck ready` lists the finished ones. Before approving one, find out whether people go there or it comes to them, and say so:

```bash
python -m recheck approve <id> --delivery centre   # or home, or both
```

A draft with an unknown delivery mode is not approved. The `recheck` commands read `RECHECK_DATABASE_URL`, and need `--live` for Supabase.

## Change codes or ranking weights

- **Codes** (`contracts/codes`): run `build_seed.py`, then run `0008_reference_data.sql` on the database again.
- **Weights** (`ranking_config.json`): raise `version`, because saved results point at the version they used. Run `build_seed.py`, then run `seed_base.sql` on the database. It makes the new version the active one and keeps the older ones.

## Write the next migration

1. Add a new file with the next number. Never change one that is live.
2. Put it between `begin;` and `commit;`, and make it safe to run again (`if not exists`, `drop policy if exists`).
3. A new table needs `enable row level security`, `revoke all on ... from anon, authenticated`, then only the grants and policies it needs. Supabase gives broad rights by default. Add the table to a list in `scripts/check_database.py`.
4. Avoid running `0010_rls.sql` again. It removes every access rule and builds only its own, so run 0013 and 0016 again after it, and any later migration that adds rules.
5. Build a new test database from all the files and run the tests. Then try the new file on a copy that has data.
6. To run old files again: 0003 to 0006 only work before 0009, because it renames what they use. From 0010 on, each file says if it is safe to run again.
7. Update `docs/schema_vs_diagrams.md` if tables or columns changed.

## Known limits

Not built yet:

- storage buckets for photos. Photos are checked in memory and dropped
- the `assessment_jobs` queue
- the daily cleanup job
- the curator console. Use SQL and `recheck` instead
- rows in `hazard_rule`
- endpoints for draft answers, shortlist and feedback. Their tables are ready

About the data:

- Nobody phones providers. "Verified" means checked against public pages on the date shown.
- Many details are unknown and stay unknown until a source states them.
- `postcode_centroids.csv` puts 47650 about 16 km from Putra Heights, so distances from that postcode are wrong.
