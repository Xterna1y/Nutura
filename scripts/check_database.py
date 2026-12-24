"""Checks that a database is set up right and shows nobody else's data. It only reads.

    python scripts/check_database.py                      uses the DATABASE_URL environment variable
    python scripts/check_database.py --env-file api/.env  uses DATABASE_URL from that file

Run it with the Python in api/.venv. Prints OK, INFO or PROBLEM lines and exits with 1 if there is a
PROBLEM. It never prints the address, the password or anything about a caregiver, only counts.
"""

import argparse
import json
import os
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import psycopg
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))

from app.core import codes  # noqa: E402

# Which directory rows belong to a service, for the check that hidden services stay hidden.
SERVICE_LINK = {
    "service": "x.id = s.id",
    "provider": "x.id = s.provider_id",
    "service_language": "x.service_id = s.id",
    "service_schedule": "x.service_id = s.id",
    "eligibility_rule": "x.service_id = s.id",
    "service_coverage_area": "x.service_id = s.id",
}
DIRECTORY = list(SERVICE_LINK)
REFERENCE = ["postcode_area", "service_category", "language", "reason_code", "hazard_class", "hazard_rule"]
REFERENCE += ["hazard_category_map", "need_category_map", "ranking_config_version"]
LOCKED = ["curator", "service_verification", "import_batch", "import_row_error", "audit_change"]
LOCKED += ["service_fact"]
CAREGIVER = ["caregiver_account", "consent_record", "profile_draft", "care_recipient"]
CAREGIVER += ["care_profile_version", "profile_need", "profile_service_type", "profile_language"]
CAREGIVER += ["recommendation_run", "recommendation_item", "item_reason", "run_concern", "shortlist_item"]
CAREGIVER += ["feedback", "home_profile", "room", "assessment", "media_upload", "derived_media"]
CAREGIVER += ["detection", "concern", "concern_event", "measurement", "fix"]
TABLES = DIRECTORY + REFERENCE + LOCKED + CAREGIVER

LISTED = "s.availability = 'active' and s.verification_status = 'verified'"
TO_CALL = "s.availability = 'draft' and s.source_type = 'official_register' and s.description_en <> ''"
Line = tuple[str, str]


def verdict(bad: list[str], good: str, problem: str) -> Line:
    return ("PROBLEM", f"{problem}: {', '.join(bad)}") if bad else ("OK", good)


def tables_with(conn: Any, role: str, tables: list[str], rights: str) -> list[str]:
    """The tables where the role has any of these rights, on the whole table or on one column."""
    on_columns = ", ".join(r for r in rights.split(", ") if r in ("select", "insert", "update"))
    rows = conn.execute(
        """select t from unnest(%s::text[]) t
           where has_table_privilege(%s, format('public.%%I', t), %s)
              or has_any_column_privilege(%s, format('public.%%I', t), %s) order by t""",
        [tables, role, rights, role, on_columns],
    )
    return [t for (t,) in rows.fetchall()]


def check(conn: Any) -> Iterator[Line]:
    """Runs inside the caller's transaction and changes nothing."""

    def one(sql: str, params: list[Any] | None = None) -> Any:
        return conn.execute(sql, params).fetchone()[0]

    # Set-up: without these the other checks cannot run.
    rls = dict(
        conn.execute(
            """select relname, relrowsecurity from pg_class
               where relnamespace = 'public'::regnamespace and relkind in ('r', 'p')
                 and relname <> 'spatial_ref_sys'"""
        ).fetchall()
    )
    missing = sorted(set(TABLES) - set(rls))
    yield verdict(missing, f"all {len(TABLES)} tables exist", "missing tables")
    if one("select count(*) from pg_roles where rolname in ('anon', 'authenticated')") < 2:
        yield "PROBLEM", "the roles anon and authenticated do not exist"
        return
    if missing:
        yield "INFO", "the other checks need every table, so they were skipped"
        return
    if hidden := [t for t in TABLES if one("select row_security_active(%s)", [f"public.{t}"])]:
        yield "PROBLEM", f"this sign-in cannot see all rows of {len(hidden)} tables. Use the postgres user"
        return
    if extra := sorted(set(rls) - set(TABLES)):
        yield "INFO", f"tables this script does not know: {', '.join(extra)}"

    # Access rules.
    off = sorted(t for t, on in rls.items() if not on)
    yield verdict(off, "row-level security is on for every table", "row-level security is off")
    write = "insert, update, delete, truncate"
    open_to_all = tables_with(conn, "anon", list(rls), f"select, {write}, references, trigger")
    yield verdict(open_to_all, "anon has no rights on any table", "anon has rights on")
    writable = tables_with(conn, "authenticated", DIRECTORY + REFERENCE, write)
    yield verdict(writable, "caregivers cannot change the directory", "caregivers can change")
    unlocked = tables_with(conn, "authenticated", LOCKED, f"select, {write}")
    yield verdict(unlocked, "caregivers cannot reach the locked tables", "caregivers can reach")
    unreadable = sorted(
        set(DIRECTORY + REFERENCE) - set(tables_with(conn, "authenticated", DIRECTORY + REFERENCE, "select"))
    )
    yield verdict(unreadable, "caregivers can read the directory", "caregivers cannot read")

    # The same tables as the owner and as a caregiver who does not exist.
    should_see = {
        t: one(
            f"select count(*) from public.{t} x "
            f"where exists (select 1 from service s where {on} and ({LISTED} or {TO_CALL}))"
        )
        for t, on in SERVICE_LINK.items()
    }
    saved = sum(one(f"select count(*) from public.{t}") for t in CAREGIVER)
    readable = tables_with(conn, "authenticated", DIRECTORY + CAREGIVER, "select")
    claims = json.dumps({"sub": str(uuid.uuid4()), "role": "authenticated"})
    conn.execute("select set_config('request.jwt.claims', %s, true)", [claims])
    conn.execute("set local role authenticated")
    sees = {t: one(f"select count(*) from public.{t}") for t in readable}
    conn.execute("reset role")
    wrong = [f"{t} shows {sees[t]} rows, not {n}" for t, n in should_see.items() if sees.get(t, n) != n]
    listed = one(f"select count(*) from service s where {LISTED}")
    to_call = one(f"select count(*) from service s where {TO_CALL}")
    yield verdict(
        wrong,
        f"caregivers see only the {listed} active and verified services and {to_call} places to call",
        "the directory shows wrong rows",
    )
    if not listed:
        yield "PROBLEM", "no service is active and verified, so the app has nothing to show"
    leaks = [f"{t} ({sees[t]} rows)" for t in CAREGIVER if sees.get(t)]
    if leaks or saved:
        yield verdict(leaks, "a new caregiver sees nobody else's rows", "a new caregiver sees rows in")
    else:
        yield "INFO", "no caregiver has saved anything yet, so their privacy could not be tried out"

    # Data.
    active = one("select count(*) from ranking_config_version where is_active")
    yield ("OK" if active == 1 else "PROBLEM"), f"{active} active ranking config (there must be 1)"
    for what, table, owner, current in (
        (
            "caregivers have more than one current result",
            "recommendation_run",
            "account_id",
            "status = 'current'",
        ),
        (
            "care recipients have more than one current profile",
            "care_profile_version",
            "care_recipient_id",
            "is_current",
        ),
    ):
        n = one(
            f"select count(*) from (select 1 from {table} where {current} "
            f"group by {owner} having count(*) > 1) x"
        )
        yield ("PROBLEM" if n else "OK"), f"{n} {what}"
    for what, sql in (
        ("description", "s.description_en = ''"),
        ("contact", "coalesce(s.phone, s.whatsapp, p.phone, p.whatsapp, p.website, '') = ''"),
        ("source", "coalesce(s.source_url, '') = '' and not s.is_demo"),
        ("checked date", "s.last_verified_at is null"),
    ):
        n = one(
            f"select count(*) from service s join provider p on p.id = s.provider_id where {LISTED} and {sql}"
        )
        yield ("PROBLEM" if n else "OK"), f"{n} visible services have no {what}"
    if n := one(f"select count(*) from service s where {LISTED} and s.is_demo"):
        yield "INFO", f"{n} visible services are made-up demo data"
    old = one(
        f"""select count(*) from service s, ranking_config_version c where {LISTED} and c.is_active
            and s.last_verified_at < now() - make_interval(months => (c.params ->> 'stale_months')::int)"""
    )
    if old:
        yield "INFO", f"{old} visible services were checked too long ago, so they get no matches"
    used = one(
        f"""select coalesce(array_agg(distinct c), '{{}}') from service s,
            unnest(s.also_provides || s.category_code) c where {LISTED}"""
    )
    if empty := [c["code"] for c in codes.load("categories") if c["code"] not in used]:
        yield "INFO", f"categories with no visible service: {', '.join(empty)}"
    else:
        yield "OK", "every category has a visible service"

    # Migrations after 0011.
    column = "select count(*) from information_schema.columns where table_schema = 'public' and table_name = "
    done = {
        "0012": not one(column + "'service' and column_name = 'google_place_id'"),
        "0013": one("select to_regclass('public.one_current_run') is not null"),
        "0014": bool(
            one(column + "'service' and column_name = 'subsidy_accepted' and domain_name = 'tri_state'")
        ),
        "0016": bool(
            one(
                "select count(*) from pg_policies where tablename = 'service' "
                "and qual like '%official_register%'"
            )
        ),
    }
    for number, applied in done.items():
        yield "INFO", f"migration {number} {'seems applied' if applied else 'is not applied yet'}"
    rules = one("select count(*) from pg_policies where policyname in ('add_when_new', 'withdraw_once')")
    if done["0013"] and not rules:
        yield "PROBLEM", "the rules from 0013 are gone. Run 0013 again, as after every run of 0010"


def connect(url: str) -> psycopg.Connection[Any]:
    conn = psycopg.connect(url, prepare_threshold=None, connect_timeout=15)
    conn.read_only = True
    # Every count comes from the same moment, even if the app is in use.
    conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
    return conn


def main() -> int:
    parser = argparse.ArgumentParser(description="Checks a NUTURA database. It only reads.")
    parser.add_argument("--env-file", type=Path, help="read DATABASE_URL from this file")
    args = parser.parse_args()
    if args.env_file and not args.env_file.is_file():
        parser.error(f"{args.env_file} does not exist")
    url = (
        dotenv_values(args.env_file).get("DATABASE_URL") if args.env_file else os.environ.get("DATABASE_URL")
    )
    if not url:
        parser.error("DATABASE_URL is not set")
    problems = 0
    try:
        with connect(url) as conn:
            for status, text in check(conn):
                problems += status == "PROBLEM"
                print(f"{status:8}{text}")
    except psycopg.Error as e:
        # The full message can hold the address or a row, so only its kind is shown.
        print(f"PROBLEM could not finish: {type(e).__name__} {e.sqlstate or '(could not connect)'}")
        problems += 1
    print(f"\n{problems} problems" if problems else "\nNo problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
