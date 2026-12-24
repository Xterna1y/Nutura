# NUTURA

Helps family caregivers of people with dementia in the Klang Valley find care services.
[HANDOVER.md](HANDOVER.md) is the brief. [docs/TEAM.md](docs/TEAM.md) says who does what next.
[docs/DECISIONS.md](docs/DECISIONS.md) lists where the code had to interpret the brief.
[db/README.md](db/README.md) is the guide to the database.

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
cd api;  pytest;  ruff check . ../scripts ../worker ../recheck;  ruff format --check . ../scripts ../worker ../recheck;  mypy app
cd app;  npm test;  npm run lint;  npm run typecheck
```

CI (`.github/workflows/ci.yml`) runs the same checks on every pull request and every push to `main`. It also runs the API against a real Postgres, which `pytest` skips on your computer unless you [set up a test database](db/README.md#set-up-a-test-database-and-run-the-tests).

## Where things are

| Folder | What is in it |
|---|---|
| `contracts/codes` | Every code and its English and BM text: questions, categories, reasons, concerns, weights |
| `contracts/openapi.yaml` | The API contract, generated from the code |
| `api/app/domain/engine` | The recommendation engine. A pure function with no database access |
| `api/app/domain/mapper` | Spoken answer to option code |
| `api/app/modules` | Endpoints, one folder per area |
| `db` | Migrations, access rules, and the real and demo services. Start with [db/README.md](db/README.md) |
| `app/src` | The Expo app |
| `worker` | Photo detection and hazard rules (Module B) |
| `recheck` | Finds care services and checks that the listed ones are still right |
| `scripts` | Generates the seed files and the API contract, and checks a database |

## After you change something

| You changed | Run from the repo folder |
|---|---|
| `db/seed/*.csv`, `db/seed/service_photos.json` or `contracts/codes` | `python scripts/build_seed.py` |
| An endpoint or its fields | `python scripts/export_openapi.py`, then `npm run api:types` in `app` |

Commit the files these write. CI fails if they are out of date.

## Connect Supabase

1. Create a project. In the SQL Editor, run every file in `db/migrations` in number order (`0001_schema.sql` to the last one), then `db/seed/seed_base.sql` and `db/seed/seed_real.sql`. `db/seed/seed.sql` holds made-up services, so use it only on test databases. Never run `db/local/supabase_shim.sql` there. For a project that already has some of the migrations, follow [Bring the live database up to date](db/README.md#bring-the-live-database-up-to-date).
2. In the Auth email templates, put `{{ .Token }}` in the message so the email shows a code instead of a link.
3. In `api/.env`, set `DATA_MODE=postgres`, `AUTH_MODE=supabase`, `DATABASE_URL` and `SUPABASE_URL`.
4. In `app/.env`, set `EXPO_PUBLIC_AUTH_MODE=supabase`, the project URL and the publishable key.
5. Run `python scripts/check_database.py --env-file api/.env`. It only reads, and lists anything that is wrong.

Keep `DATABASE_URL` and the secret key out of Git and out of `app/.env`.

## Working together

- Branch from `main`, for example `yusri/engine-stage-fit`. Open a pull request and ask one person to review it.
- Never edit `openapi.yaml`, `schema.d.ts`, `0008_reference_data.sql` or `db/seed/*.sql` by hand.
- Tell the group before changing anything in `contracts`, because both the app and the API read it.

Postcode locations come from [GeoNames](https://www.geonames.org/) (CC BY 4.0). Keep this credit.
