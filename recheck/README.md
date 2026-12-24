# Recheck

Two jobs. It uses rules only: no LLM and no browser.

1. **Recheck** the places in `services_real.csv` and report what changed. It never edits that file.
2. **Find** new places and keep them in the database as unverified drafts. See "New places" below.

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
- `discover` lists places on the registers that are not in the list, with day centres and names that mention dementia
  first. It remembers what it has shown and never adds a place. It reads the JKM elderly and mixed care centres and
  the Health Ministry's licensed nursing homes. They do not say who offers dementia care, and they have no home care,
  clinics, transport or shops.
- `apply` writes a new list with only the rows you marked `yes` in the `accept` column. It never touches
  `status` or `verification_status`.

## New places

These commands need a database with migrations up to 0015, the Python in `api/.venv` and `RECHECK_DATABASE_URL`. They refuse a
database that is not on this computer unless you add `--live`.

| Command | Who | What it does |
|---|---|---|
| `drafts` | Engine | Saves places from the registers with `availability = 'draft'`. Once one has a description, the app lists it under "More places nearby to call" |
| `todo --need website` | Assistant | Prints places that need a website search |
| `collect` | Engine | Reads the websites for phones, prices, hours and social pages |
| `todo --need description` | Assistant | Prints places that need a description, with every fact |
| `review answers.json` | Engine | Saves the assistant's findings, after checking each quote is really on the page |
| `ready` | You | Lists finished drafts and anything that needs a look |
| `approve <id>` | **You** | Shows a draft in the app, verified today. Add `--delivery centre`, `home` or `both` if the draft does not say where the care happens |
| `photos` | Engine | Saves the photos in `db/seed/service_photos.json`. The assistant or a person picks them by hand from the homes' own websites. Leave out a photo if a resident can be recognised or the branch is unclear |

The assistant's instructions are in `REVIEW_TASK.md`. To start, tell a new session: "Follow recheck/REVIEW_TASK.md".

`reviews/` keeps the saved answers, one file for each batch. Draft ids never change, so the same files can be saved into
another database after `drafts`.

`service_fact` holds the source and quote for each fact. `provider.social_links` holds one page per social site,
found on the provider's own website. The pages themselves are never read, because those sites disallow it.

## What the results mean

| Result | Evidence |
|---|---|
| Active | A dated sign of activity in the last 92 days |
| Likely active | The last dated sign is up to a year old, and the site is not failing |
| Unsure | No dated sign or one over a year old, 2 failed checks, a "paused" notice, or a page that lost the name |
| Likely closed | The page says so, or 3 failed checks on different days over at least 14 days with no other sign |

A check that robots.txt or the site refused counts as "not checked", never as a failure.
The app only matches `active` and `verified` places. A `draft` from an official register can appear under "More places nearby to call", marked not verified. `retired`, `stale` and other `unverified` ones are hidden.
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
