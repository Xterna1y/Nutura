# NUTURA

Helps family caregivers of people with dementia in the Klang Valley find care services.
[HANDOVER.md](HANDOVER.md) is the brief. [docs/TEAM.md](docs/TEAM.md) says who does what next.
[docs/DECISIONS.md](docs/DECISIONS.md) lists where the code had to interpret the brief.

## Run it on your computer

You need Python 3.11 or newer, Node 22 and Git. You do not need Supabase to start: the API runs on demo data held in memory, and any email with any 6 digits signs you in.

**1. API** (Windows PowerShell, from the repo folder)

```powershell
cd api
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0
```

Open http://localhost:8000/docs to try the endpoints. On macOS, activate with `source .venv/bin/activate` and use `cp`.

**2. App** (a second terminal)

```powershell
cd app
npm install
copy .env.example .env
npx expo start
```

Press `w` for the browser, or scan the QR code with Expo Go on a phone on the same Wi-Fi. If the phone says it cannot reach NUTURA, allow Python through Windows Firewall for private networks.

In memory mode, restarting the API clears everything saved. The app then asks for consent again.

## Check your work

```powershell
cd api;  pytest;  ruff check . ../scripts ../worker;  mypy app
cd app;  npm test;  npm run lint;  npm run typecheck
```

To turn on CI, move `docs/ci.yml` to `.github/workflows/ci.yml` once. It then runs the same checks on every pull request, and also runs the API against a real Postgres.

## Where things are

| Folder | What is in it |
|---|---|
| `contracts/codes` | Every code and its English and BM text: questions, categories, reasons, concerns, weights |
| `contracts/openapi.yaml` | The API contract, generated from the code |
| `api/app/domain/engine` | The recommendation engine. A pure function with no database access |
| `api/app/domain/mapper` | Spoken answer to option code |
| `api/app/modules` | Endpoints, one folder per area |
| `db` | Migrations, security policies and demo services |
| `app/src` | The Expo app |
| `worker` | Photo detection and hazard rules (Module B) |

## After you change something

| You changed | Run from the repo folder |
|---|---|
| `db/seed/*.csv` or `ranking_config.json` | `python scripts/build_seed.py` |
| An endpoint or its fields | `python scripts/export_openapi.py`, then `npm run api:types` in `app` |

Commit the files these write. CI fails if they are out of date.

## Connect Supabase

1. Create a project. In the SQL Editor, run `db/migrations/0001_schema.sql`, then `0002_rls.sql`, `0003_show_unverified.sql`, `0004_drafts.sql`, `0005_verified_only.sql`, `0006_google_place.sql` and `db/seed/seed.sql`. For the real services, run `db/seed/seed_real.sql` last. Never run `db/local/supabase_shim.sql` there.
2. In the Auth email templates, put `{{ .Token }}` in the message so the email shows a code instead of a link.
3. In `api/.env`, set `DATA_MODE=postgres`, `AUTH_MODE=supabase`, `DATABASE_URL` and `SUPABASE_URL`.
4. In `app/.env`, set `EXPO_PUBLIC_AUTH_MODE=supabase`, the project URL and the publishable key.

Keep `DATABASE_URL` and the secret key out of Git and out of `app/.env`.

## Working together

- Branch from `main`, for example `yusri/engine-stage-fit`. Open a pull request and ask one person to review it.
- Never edit `openapi.yaml`, `schema.d.ts` or `seed.sql` by hand.
- Tell the group before changing anything in `contracts`, because both the app and the API read it.

Postcode locations come from [GeoNames](https://www.geonames.org/) (CC BY 4.0). Keep this credit.
