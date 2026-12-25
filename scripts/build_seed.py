"""Writes the seed SQL from the CSV files and contracts/codes.

db/migrations/0008_reference_data.sql  code tables from contracts/codes. Safe to run again.
seed_base.sql  postcodes and the ranking config. Every database needs it.
seed.sql       made-up demo services, for tests and local use. Run it after seed_base.sql.
seed_real.sql  real services. Run it after seed_base.sql.

All of them can be run again.

Run from the repo root after changing any of them:  python scripts/build_seed.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))

from app.core import codes  # noqa: E402
from app.modules.directory import seed_loader  # noqa: E402


def lit(value: object) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, int | float):
        return str(value)
    if isinstance(value, list):
        return f"array[{', '.join(lit(v) for v in value)}]::text[]"
    if isinstance(value, dict):
        return lit(json.dumps(value)) + "::jsonb"
    return "'" + str(value).replace("'", "''") + "'"


def insert(
    table: str,
    columns: str,
    rows: list[str],
    upsert: bool = False,
    key: str = "id",
    on_update: dict[str, str] | None = None,
) -> str:
    """on_update gives the new value of a column when the row already exists. The default is the file's."""
    end = ""
    if upsert:
        keys = key.split(", ")
        new = {c: f"excluded.{c}" for c in columns.split(", ") if c not in keys} | (on_update or {})
        changes = ", ".join(f"{c} = {value}" for c, value in new.items())
        end = (
            f"\n  on conflict ({key}) do update set {changes}"
            if changes
            else f"\n  on conflict ({key}) do nothing"
        )
    return f"insert into {table} ({columns}) values\n  " + ",\n  ".join(rows) + end + ";\n"


def point(row: dict) -> str:
    if row["lat"] is None:
        return "'POINT EMPTY'::geography"  # no known address; matched by coverage area only
    return f"st_point({row['lng']}, {row['lat']})::geography"


def checked(s: dict) -> str:
    """Midnight in Malaysia on the day it was verified."""
    if s["verified_days_ago"] is not None:
        day = f"current_date - {s['verified_days_ago']}"
    elif s["last_verified_at"] is None:
        return "null"
    else:
        day = f"{lit(s['last_verified_at'])}::date"
    return f"({day})::timestamp at time zone 'Asia/Kuala_Lumpur'"


def state(postcode: str) -> str:
    if "50000" <= postcode <= "60999":
        return "Kuala Lumpur"
    if "62000" <= postcode <= "62999":
        return "Putrajaya"
    return "Selangor"


# Loading a file again never brings back a service that was retired in the database.
KEEP_RETIRED = {"availability": "service.availability"}
# A real service stays verified only if the file says so too. Between two checks, the newer one counts.
KEEP_NEWER_CHECK = {
    "verification_status": "case when excluded.verification_status <> 'verified' "
    "or excluded.last_verified_at > coalesce(service.last_verified_at, '-infinity') "
    "then excluded.verification_status else service.verification_status end",
    "last_verified_at": "greatest(service.last_verified_at, excluded.last_verified_at)",
}


CHILDREN = ["service_language", "service_schedule", "eligibility_rule", "service_coverage_area"]


def directory_sql(services: list[dict], on_update: dict[str, str]) -> list[str]:
    providers = {s["provider_id"]: s for s in services}
    contact = ["provider_name", "phone", "whatsapp", "website"]
    flags = ["transport", "nursing_care", "dementia_trained", "secure_environment", "personal_care"]
    plain = ["id", "provider_id", "category_code", "also_provides", "name_en", "name_ms", "description_en"]
    plain += ["area_name", "address", "postcode", *flags, "stages_served", "verification_status"]
    plain += ["cost_min", "cost_max", "cost_unit", "subsidy_accepted", "source_type", "source_url", "is_demo"]
    # The CSV files keep the names the API uses. These are the database's names for them.
    renamed = {"stable_id": "key", "availability": "status", "wheelchair_access": "step_free"}

    def rows(fn) -> list[str]:
        return [f"({', '.join(r)})" for s in services for r in fn(s)]

    def mode(s: dict) -> str:
        return lit("home" if s["home_based"] else "centre")

    ids = ", ".join(lit(s["id"]) for s in services)
    return [
        # Updated in place, so caregivers' saved results keep pointing at these services.
        *(f"delete from {t} where service_id in ({ids});\n" for t in CHILDREN),
        insert(
            "provider",
            "id, name, phone, whatsapp, website",
            [f"({', '.join([lit(i), *(lit(s[k]) for k in contact)])})" for i, s in providers.items()],
            upsert=True,
        ),
        insert(
            "service",
            ", ".join([*plain, *renamed]) + ", photos, delivery_mode, location, last_verified_at",
            rows(
                lambda s: [
                    [
                        *(lit(s[k]) for k in plain),
                        *(lit(s[k]) for k in renamed.values()),
                        lit(json.dumps(s["photos"])) + "::jsonb",
                        mode(s),
                        point(s),
                        checked(s),
                    ],
                ]
            ),
            upsert=True,
            on_update=on_update,
        ),
        insert(
            "service_language",
            "service_id, language_code",
            rows(lambda s: [[lit(s["id"]), lit(x)] for x in s["languages"]]),
        ),
        insert(
            "service_schedule",
            "service_id, slot_code",
            rows(lambda s: [[lit(s["id"]), lit(x)] for x in s["schedule"]]),
        ),
        insert(
            "eligibility_rule",
            "service_id, attribute, operator, value",
            rows(
                lambda s: [
                    [lit(s["id"]), lit(r["attribute"]), lit(r["operator"]), lit(json.dumps(r["value"]))]
                    for r in s["rules"]
                ]
            ),
        ),
        insert(
            "service_coverage_area",
            "service_id, area_code",
            rows(lambda s: [[lit(s["id"]), lit(x)] for x in s["coverage"]]),
        ),
    ]


# Found by Reo's detector or by a room rule (realignment doc, hazards table). The rest are reported
# by the caregiver.
FOUND_BY_RULE = {"NO_GRAB_BAR", "STAIRS_NO_HANDRAIL", "LOW_LIGHT"}
# Not visible to the detector, so only the caregiver can report them.
FOUND_BY_HAND = {"SLIPPERY_FLOOR", "UNSECURED_EXIT", "FIRE_RISK"}


def found_by(code: str) -> str:
    return "rule" if code in FOUND_BY_RULE else "manual" if code in FOUND_BY_HAND else "detector"


def reference_sql() -> list[str]:
    # The app's language files hold the sentences. The contract holds codes only.
    sentences = json.loads((ROOT / "app/src/i18n/en.json").read_text(encoding="utf-8"))["reason"]
    sentences["HOME_CONCERN"] = sentences["BOOST_HOME_CONCERN_points"]

    def label(x: dict) -> list[str]:
        return [lit(x["code"]), lit(x["label"]["en"]), lit(x["label"]["ms"])]

    def links(code: str, categories: list[str]) -> list[str]:
        return [
            f"({lit(code)}, {lit(c)}, {lit('primary' if n == 0 else 'related')})"
            for n, c in enumerate(categories)
        ]

    languages = next(q for q in codes.questions() if q["field"] == "languages")["options"]
    concerns = codes.load("concerns")
    situations = [s for s in codes.load("suggestions") if s.get("categories")]
    return [
        insert(
            "service_category",
            "code, name_en, name_ms",
            [f"({', '.join(label(c))})" for c in codes.load("categories")],
            upsert=True,
            key="code",
        ),
        insert(
            "language",
            "code, name_en, name_ms",
            [f"({', '.join(label(x))})" for x in languages if x["code"] != "ANY"],
            upsert=True,
            key="code",
        ),
        insert(
            "reason_code",
            "code, kind, description",
            [
                f"({lit(r['code'])}, {lit(r['kind'])}, {lit(sentences[r['code']])})"
                for r in codes.load("reasons")
            ],
            upsert=True,
            key="code",
        ),
        insert(
            "hazard_class",
            "code, name_en, name_ms, found_by",
            [f"({', '.join(label(c))}, {lit(found_by(c['code']))})" for c in concerns],
            upsert=True,
            key="code",
        ),
        "delete from hazard_category_map;\n",
        insert(
            "hazard_category_map",
            "hazard_code, category_code, link_type",
            [r for c in concerns for r in links(c["code"], c["categories"])],
        ),
        "delete from need_category_map;\n",
        insert(
            "need_category_map",
            "situation_code, category_code, link_type",
            [r for s in situations for r in links(s["code"], s["categories"])],
        ),
    ]


def write(target: Path, parts: list[str], what: str) -> None:
    target.write_text("\n".join(parts), encoding="utf-8", newline="\n")
    print(f"Wrote {target.relative_to(ROOT)}: {what}")


def main() -> None:
    demo, real, places = seed_loader.services("demo"), seed_loader.services("real"), seed_loader.postcodes()
    cfg = codes.load("ranking_config")
    parts = [
        "-- Generated by scripts/build_seed.py from contracts/codes. Edit those files instead.\n",
        "-- Run after 0007_reference_tables.sql. Safe to run again after the codes change.\n",
        "begin;\n",
        *reference_sql(),
        "commit;\n",
    ]
    write(ROOT / "db/migrations/0008_reference_data.sql", parts, "code tables")

    parts = [
        "-- Generated by scripts/build_seed.py. Edit the files it reads instead.\n",
        "-- Postcodes and the ranking config. Every database needs them. Safe to run again.\n",
        "-- Postcode points: GeoNames, CC BY 4.0.\n",
        "begin;\n",
        # Updated in place, because saved profiles and services point at them.
        insert(
            "postcode_area",
            "postcode, area_code, area_name, state, centroid",
            [
                f"({lit(p)}, {lit(r['area_code'])}, {lit(r['area_name'])}, {lit(state(p))}, {point(r)})"
                for p, r in places.items()
            ],
            upsert=True,
            key="postcode",
        ),
        # Only one version can be active. Older ones stay, because saved results point at them.
        f"update ranking_config_version set is_active = false where version_no <> {cfg['version']};\n",
        f"insert into ranking_config_version (version_no, weights, params, is_active) values "
        f"({cfg['version']}, {lit(cfg['weights'])}, {lit(cfg['parameters'])}, true)\n"
        "  on conflict (version_no) do update "
        "set weights = excluded.weights, params = excluded.params, is_active = true;\n",
        "commit;\n",
    ]
    write(seed_loader.SEED_DIR / "seed_base.sql", parts, f"{len(places)} postcodes")

    parts = [
        "-- Generated by scripts/build_seed.py. Edit the CSV files instead.\n",
        "-- Every service here is made-up demo data. Run seed_base.sql first. Safe to run again.\n",
        "begin;\n",
        "-- Stops on a database whose demo services were removed, so they never come back by accident.\n"
        "do $$ begin\n"
        "  if exists (select 1 from service where not is_demo)\n"
        "     and not exists (select 1 from service where is_demo) then\n"
        "    raise exception 'this database holds only real services, so the demo ones were not loaded';\n"
        "  end if;\n"
        "end $$;\n",
        *directory_sql(demo, KEEP_RETIRED),
        "commit;\n",
    ]
    write(seed_loader.SEED_DIR / "seed.sql", parts, f"{len(demo)} services")

    parts = [
        "-- Generated by scripts/build_seed.py. Edit services_real.csv instead.\n",
        "-- Real providers, from public pages. Run seed_base.sql first. Demo services are left alone.\n",
        "-- Running it again keeps what was retired. A service this file does not call verified is hidden.\n",
        "begin;\n",
        *directory_sql(real, KEEP_RETIRED | KEEP_NEWER_CHECK),
        "commit;\n",
    ]
    write(seed_loader.SEED_DIR / "seed_real.sql", parts, f"{len(real)} services")


if __name__ == "__main__":
    main()
