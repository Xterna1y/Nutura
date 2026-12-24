# Recheck

Reads the public pages of the real care services again and reports what changed. It uses rules only: no LLM, no
browser and no packages beyond Python itself. It never writes to the database or to `services_real.csv`.

```bash
python -m recheck demo
python -m recheck run
python -m recheck discover
python -m recheck apply recheck/data/reports/<run>_changes.csv db/seed/services_real_new.csv
```

- `demo` replays four made-up places from saved pages. It needs no internet.
- `run` reads every page in `sources.csv`, about 3 seconds apart on each site, and the JKM register. It saves a
  snapshot and a report in `recheck/data/`, which Git ignores. Use `--list` if the list is somewhere else and
  `--only key1,key2` for a few places.
- `discover` lists elderly care centres on the JKM register that are not in the list, with day centres and names
  that mention dementia first. It remembers what it has shown and never adds a place. The register does not say who
  offers dementia care, and it has no home care, clinics, transport or shops.
- `apply` writes a new list with only the rows you marked `yes` in the `accept` column. It never touches
  `status` or `verification_status`.

## What the results mean

| Result | Evidence |
|---|---|
| Active | A dated sign of activity in the last 92 days |
| Likely active | The last dated sign is up to a year old, and the site is not failing |
| Unsure | No dated sign or one over a year old, 2 failed checks, a "paused" notice, or a page that lost the name |
| Likely closed | The page says so, or 3 failed checks on different days over at least 14 days with no other sign |

A check that robots.txt or the site refused counts as "not checked", never as a failure.
The app only shows services that are `active` and `verified`, so `stale` hides a place as much as `retired` does.
That is why "Unsure" stays in the report.

## Keeping sources.csv up to date

- `own_pages` describe this branch or service. `group_pages` cover the whole company, so a new number found only
  there is reported as "branch unclear".
- Facebook is never fetched, because its robots.txt disallows it. Open the pages the report lists, then type the
  newest post date into `sign_date`.
- `sign_covers` is `service`, `group` or `business`. Use `business` when the post only proves that the
  organisation is open, such as a hospital with a memory clinic.
- `fb_branch` and `jkm_branch` say whether that source is for the `same` branch, an `other` one or `unclear`.

Snapshots hold facts such as phones and prices, not page text, because pages can name staff and patients.
If you change a rule in `extract.py`, raise `RULES_VERSION`.
