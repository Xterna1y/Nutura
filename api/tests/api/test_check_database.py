"""scripts/check_database.py against the test database, broken on purpose. Every change is rolled back."""

import sys

import psycopg
import pytest
from scripts import check_database

from tests.api.test_postgres import DATABASE_URL, pytestmark  # noqa: F401


@pytest.fixture
def conn():
    with psycopg.connect(DATABASE_URL) as c:
        # One caregiver with a profile and a result, so there is something to leak.
        c.execute(
            """with u as (insert into auth.users (id) values (gen_random_uuid()) returning id),
                 a as (insert into caregiver_account (id) select id from u returning id),
                 r as (insert into care_recipient (account_id) select id from a returning id, account_id),
                 v as (insert into care_profile_version (care_recipient_id, version_no, schema_version,
                         is_current, postcode) select id, 1, '1.0', true, '47301' from r returning id)
               insert into recommendation_run (account_id, profile_version_id, config_version_id,
                 algorithm_version, approved_categories)
               select r.account_id, v.id, c.id, '1', '{}'
               from r, v, ranking_config_version c where c.is_active"""
        )
        yield c
        c.rollback()


def problems(conn):
    return [text for status, text in check_database.check(conn) if status == "PROBLEM"]


def test_a_good_database_has_no_problems(conn):
    assert problems(conn) == []


PLACE_TO_CALL = """update service set availability = 'draft', verification_status = 'unverified',
    last_verified_at = null, source_type = 'official_register'
    where name_en = (select min(name_en) from service)"""


def test_places_to_call_are_expected(conn):
    conn.execute(PLACE_TO_CALL)
    assert problems(conn) == []


@pytest.mark.parametrize(
    ("sql", "expected"),
    [
        ("drop table fix", "missing tables: fix"),
        ("alter table room disable row level security", "row-level security is off: room"),
        ("create table notes (id int)", "row-level security is off: notes"),
        ("grant select on service to anon", "anon has rights on: service"),
        ("grant select (name) on provider to anon", "anon has rights on: provider"),
        ("grant update (name_en) on service to authenticated", "caregivers can change: service"),
        ("grant select on service_fact to authenticated", "caregivers can reach: service_fact"),
        ("revoke select on provider from authenticated", "caregivers cannot read: provider"),
        (
            "update service set availability = 'draft' where name_en = (select min(name_en) from service); "
            "create policy x on service for select using (true)",
            "the directory shows wrong rows: service",
        ),
        (
            PLACE_TO_CALL + "; update service set description_en = '' where availability = 'draft'; "
            "create policy x on service for select using (true)",
            "the directory shows wrong rows: service",
        ),
        ("drop policy read_listed on service", "the directory shows wrong rows: service shows 0"),
        ("create policy x on care_recipient for select using (true)", "a new caregiver sees rows in: care_r"),
        ("update service set availability = 'retired'", "no service is active and verified"),
        ("update ranking_config_version set is_active = false", "0 active ranking config"),
        (
            "drop index one_current_run; insert into recommendation_run (account_id, profile_version_id, "
            "config_version_id, algorithm_version, approved_categories) select account_id, "
            "profile_version_id, config_version_id, '1', '{}' from recommendation_run "
            "where created_at = now()",
            "1 caregivers have more than one current result",
        ),
        (
            "drop index one_current_profile; insert into care_profile_version (care_recipient_id, "
            "version_no, schema_version, is_current, postcode) select care_recipient_id, 2, '1.0', "
            "true, postcode from care_profile_version where created_at = now()",
            "1 care recipients have more than one current profile",
        ),
        (
            "update service set description_en = '' where name_en = (select min(name_en) from service "
            "where availability = 'active' and verification_status = 'verified')",
            "1 visible services have no description",
        ),
        (
            "update provider set phone = null, whatsapp = null, website = ''; "
            "update service set phone = null, whatsapp = null",
            "visible services have no contact",
        ),
        ("update service set is_demo = false, source_url = null", "visible services have no source"),
        (
            "alter table service drop constraint service_check; update service set last_verified_at = null",
            "visible services have no checked date",
        ),
        ((check_database.ROOT / "db/migrations/0010_rls.sql").read_text(encoding="utf-8"), "Run 0013 again"),
    ],
)
def test_each_problem_is_found(conn, sql, expected):
    conn.execute(sql.replace("\nbegin;\n", "\n").replace("\ncommit;\n", "\n"))
    assert any(expected in p for p in problems(conn)), problems(conn)


def test_categories_and_migrations_are_information(conn):
    conn.execute(
        "update service set availability = 'retired' "
        "where category_code = 'REHAB' or 'REHAB' = any(also_provides)"
    )
    conn.execute("alter table service add column if not exists google_place_id text")
    conn.execute(
        "alter table service alter column subsidy_accepted drop default, "
        "alter column subsidy_accepted type tri_state using 'unknown'"
    )
    lines = list(check_database.check(conn))
    assert ("INFO", "categories with no visible service: REHAB") in lines
    assert ("INFO", "migration 0012 is not applied yet") in lines
    assert ("INFO", "migration 0013 seems applied") in lines
    assert ("INFO", "migration 0014 seems applied") in lines
    assert ("INFO", "migration 0016 seems applied") in lines
    assert "PROBLEM" not in {status for status, _ in lines}


def test_it_cannot_write():
    with check_database.connect(DATABASE_URL) as conn:
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
            conn.execute("update service set name_en = 'x'")


def test_the_command(monkeypatch, capsys, tmp_path):
    file = tmp_path / "settings"
    monkeypatch.setattr(sys, "argv", ["check_database.py", "--env-file", str(file)])
    monkeypatch.setenv("DATABASE_URL", "the file must win over this")
    file.write_text(f"DATABASE_URL={DATABASE_URL}\n")
    assert check_database.main() == 0
    assert "No problems" in capsys.readouterr().out

    for url in ("postgresql://someone:hunter2@127.0.0.1:1/secretdb", "postgresql://someone:hunter2@[bad"):
        file.write_text(f"DATABASE_URL={url}\n")
        assert check_database.main() == 1
        shown = "".join(capsys.readouterr())
        assert "PROBLEM" in shown
        assert not any(x in shown for x in ("hunter2", "someone", "127.0.0.1", "secretdb"))
