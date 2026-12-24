"""What nobody has confirmed stays unknown, and both data modes give the same directory.

The database tests need TEST_DATABASE_URL, like test_postgres.py.
"""

import csv

import psycopg
import pytest
from psycopg.rows import dict_row

from app.core import codes
from app.core.config import REPO_ROOT
from app.modules.directory import seed_loader
from app.modules.directory.repository import MemoryDirectory, PostgresDirectory
from tests.api.test_flow import recommend, save
from tests.api.test_postgres import DATABASE_URL, pytestmark, real_directory, run, sign_in  # noqa: F401

needs_database, pytestmark = pytestmark, []  # only some tests here need it
MIGRATION = REPO_ROOT / "db/migrations/0014_unknown_stays_unknown.sql"
SERVICE = {s["key"]: s["id"] for s in seed_loader.services()}


@pytest.fixture
def conn():
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as c:
        yield c
        c.rollback()


@pytest.mark.parametrize(("written", "loaded"), [("", "unknown"), ("yes", "yes"), ("no", "no")])
def test_a_blank_subsidy_loads_as_unknown(tmp_path, monkeypatch, written, loaded):
    with open(seed_loader.SEED_DIR / "services.csv", encoding="utf-8") as f:
        row = {**next(csv.DictReader(f)), "subsidy_accepted": written}
    with open(tmp_path / "services.csv", "w", encoding="utf-8", newline="") as f:
        out = csv.DictWriter(f, row)
        out.writeheader()
        out.writerow(row)
    seed_loader.postcodes(), seed_loader.photos()  # read from the real folder first
    monkeypatch.setattr(seed_loader, "SEED_DIR", tmp_path)
    assert seed_loader.services.__wrapped__("demo")[0]["subsidy_accepted"] == loaded


def test_free_only_shows_priced_services_to_check(client, example):
    answers = {**example, "budget_band": "FREE_ONLY"}
    found = recommend(client, save(client, answers), codes.category_codes())
    to_check = {i["service_id"]: [r["code"] for r in i["reasons"]] for i in found["unconfirmed"]}
    assert "UNKNOWN_SUBSIDY" in to_check[SERVICE["damai-day"]]
    assert SERVICE["kl-memory"] in {i["service_id"] for i in found["confirmed"]}


def test_detail_lists_an_unknown_subsidy(client):
    def detail(key):
        return client.get(f"/v1/services/{SERVICE[key]}").json()

    assert detail("damai-day")["subsidy_accepted"] == "unknown"
    assert "subsidy_accepted" in detail("damai-day")["unknown_fields"]
    assert "subsidy_accepted" not in detail("harapan-day")["unknown_fields"]


# The database ---------------------------------------------------------------


def check_distances(conn):
    postgres, memory = PostgresDirectory(conn), MemoryDirectory()
    for postcode in seed_loader.postcodes():
        a, b = (
            {r["id"]: r["distance_km"] for r in d.candidates(postcode) if r["distance_km"] is not None}
            for d in (postgres, memory)
        )
        assert a and a == pytest.approx(b, abs=1e-6), postcode
        for limit in (5, 10, 20, 30):
            within = [{i for i, km in d.items() if km <= limit} for d in (a, b)]
            assert within[0] == within[1], (postcode, limit)


@needs_database
def test_demo_distances_match_memory_mode(conn):
    check_distances(conn)


@needs_database
def test_real_distances_match_memory_mode(real_directory, conn):  # noqa: F811
    check_distances(conn)


@needs_database
def test_languages_are_named_in_the_same_order(sign_in, client, example):  # noqa: F811
    example["languages"] = ["TAMIL", "MANDARIN", "ENGLISH", "MALAY"]

    def named(found):
        items = [i for g in ("confirmed", "unconfirmed") for i in found[g]]
        reasons = [(i["service_id"], r) for i in items for r in i["reasons"]]
        return {s: r["params"]["languages"] for s, r in reasons if r["code"] == "MATCHED_LANGUAGE"}

    in_postgres, in_memory = named(run(sign_in(), example)), named(run_in_memory(example))
    assert in_postgres == in_memory and any(len(x) > 1 for x in in_memory.values())


def run_in_memory(example):
    from dataclasses import asdict
    from datetime import date

    from app.domain.engine.pipeline import recommend as engine
    from app.domain.engine.types import RankingConfig
    from app.domain.profile import MatchingProfile
    from app.modules.directory.service import to_engine
    from app.modules.recommendations.service import reference
    from tests.api.test_postgres import APPROVED

    services = [to_engine(r) for r in MemoryDirectory().candidates(example["area"]["postcode"])]
    config = RankingConfig(**codes.load("ranking_config"))
    return asdict(
        engine(MatchingProfile(**example), services, APPROVED, [], config, reference(), date.today())
    )


@needs_database
def test_a_service_with_an_unknown_delivery_mode_still_works(conn, sign_in):  # noqa: F811
    one = [SERVICE["damai-day"]]
    client = sign_in()
    conn.execute("update service set delivery_mode = 'unknown' where id = %s", one)
    conn.commit()
    try:
        assert client.get(f"/v1/services/{one[0]}").json()["home_based"] is False
        row = next(r for r in PostgresDirectory(conn).candidates("47301") if r["id"] == one[0])
        assert row["home_based"] is False and row["distance_km"] > 0
    finally:
        conn.execute("update service set delivery_mode = 'centre' where id = %s", one)
        conn.commit()


@needs_database
def test_the_migration_keeps_yes_and_turns_the_rest_into_unknown(conn):
    """Puts the old column back, then runs 0014 twice. All of it is rolled back."""
    conn.execute(
        "alter table service alter subsidy_accepted type boolean using subsidy_accepted::text = 'yes', "
        "alter subsidy_accepted set default false, alter subsidy_accepted set not null"
    )
    conn.execute("delete from reason_code where code = 'UNKNOWN_SUBSIDY'")
    draft, centre, home = SERVICE["cahaya-day"], SERVICE["damai-day"], SERVICE["setia-home"]
    conn.execute("update service set availability = 'draft' where id = any(%s::uuid[])", [[draft, home]])
    sql = MIGRATION.read_text(encoding="utf-8").replace("\nbegin;\n", "\n").replace("\ncommit;\n", "\n")

    def modes():
        rows = conn.execute("select id::text, delivery_mode, subsidy_accepted from service").fetchall()
        return {r["id"]: (r["delivery_mode"], r["subsidy_accepted"]) for r in rows}

    conn.execute(sql)
    found = modes()
    assert (found[draft], found[centre], found[home]) == (
        ("unknown", "unknown"),
        ("centre", "unknown"),
        ("home", "unknown"),
    )
    assert {i for i, (_, s) in found.items() if s == "yes"} == {SERVICE["harapan-day"], SERVICE["kl-memory"]}
    text = next(r["text"]["en"] for r in codes.load("reasons") if r["code"] == "UNKNOWN_SUBSIDY")
    reason = conn.execute("select kind, description from reason_code where code = 'UNKNOWN_SUBSIDY'")
    assert reason.fetchone() == {"kind": "unknown", "description": text}
    # What people confirm afterwards is kept when it runs again.
    conn.execute(
        "update service set delivery_mode = 'centre', subsidy_accepted = 'no' where id = %s", [draft]
    )
    conn.execute(sql)
    assert modes() == {**found, draft: ("centre", "no")}
