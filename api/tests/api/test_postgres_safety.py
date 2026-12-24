"""What must hold with two devices, with direct access to the database, and when a seed file is run again.

Needs TEST_DATABASE_URL, like test_postgres.py.
"""

import json
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest

from app.core.config import REPO_ROOT
from tests.api.test_flow import photo
from tests.api.test_postgres import APPROVED, DATABASE_URL, pytestmark, run, sign_in  # noqa: F401

DENIED = psycopg.errors.InsufficientPrivilege


@pytest.fixture
def conn():
    with psycopg.connect(DATABASE_URL, autocommit=True) as c:
        yield c


def become(conn, user):
    conn.execute("reset role")
    conn.execute("select set_config('request.jwt.claims', %s, false)", [json.dumps({"sub": user})])
    conn.execute("set role authenticated")


def together(*calls):
    with ThreadPoolExecutor(len(calls)) as pool:
        return [f.result() for f in [pool.submit(c) for c in calls]]


def ask(client, version, categories=APPROVED):
    body = {"profile_version_id": version, "approved_categories": categories}
    return client.post("/v1/recommendations", json=body)


def save(client, answers):
    return client.post("/v1/profile/versions", json=answers).json()["profile_version_id"]


# Two devices ----------------------------------------------------------------


def test_two_devices_ask_for_results_together(sign_in, conn, example):  # noqa: F811
    client = sign_in()
    version = save(client, example)
    choices = [APPROVED, [*APPROVED, "HOME_CARE"]]
    for _ in range(10):
        replies = together(*(lambda c=c: ask(client, version, c) for c in choices))
        assert [r.status_code for r in replies] == [201, 201]
        assert [r.json()["approved_categories"] for r in replies] == choices  # each gets its own
        me = [client.headers["X-Test-User"]]
        current = "select id::text from recommendation_run where account_id = %s and status = 'current'"
        [(run_id,)] = conn.execute(current, me).fetchall()
        assert client.get("/v1/recommendations/current").json()["run_id"] == run_id


def test_results_never_use_old_answers_as_current(sign_in, example):  # noqa: F811
    client = sign_in()
    for _ in range(10):
        old = save(client, example)
        _, new = together(lambda v=old: ask(client, v), lambda: save(client, example))
        found = client.get("/v1/recommendations/current").json()
        assert found["status"] == "outdated" or found["profile_version_id"] == new


def test_two_devices_give_consent_together(sign_in, conn):  # noqa: F811
    client = sign_in()
    body = {"purpose": "general", "notice_version": "2", "granted": True}
    for _ in range(10):
        replies = together(*[lambda: client.post("/v1/consents", json=body)] * 2)
        assert [r.status_code for r in replies] == [201, 201]
    history = conn.execute(
        "select given_at, withdrawn_at from consent_record where account_id = %s "
        "and consent_type = 'general' order by given_at",
        [client.headers["X-Test-User"]],
    ).fetchall()
    assert len(history) == 21
    assert [w for _, w in history].count(None) == 1 and history[-1][1] is None
    assert all(given <= withdrawn for given, withdrawn in history[:-1])


# A caregiver who goes around the API ----------------------------------------


@pytest.fixture
def owner(sign_in, conn, example):  # noqa: F811
    """A caregiver with a result that a confirmed concern boosted. Gives their ids."""
    client = sign_in()
    r = client.post("/v1/assessments", data={"room_type": "BATHROOM"}, files=[("photos", photo())]).json()
    concern = r["concerns"][0]["id"]
    assert client.patch(f"/v1/concerns/{concern}", json={"action": "confirm"}).status_code == 200
    found = run(client, example)
    ids = {"user": client.headers["X-Test-User"], "assessment": r["assessment_id"], "concern": concern}
    ids |= {"run": found["run_id"], "version": found["profile_version_id"]}
    sql = "select id::text, service_id::text from recommendation_item where run_id = %s limit 1"
    ids["item"], ids["service"] = conn.execute(sql, [ids["run"]]).fetchone()
    ids["room"] = conn.execute("select room_id::text from concern where id = %s", [concern]).fetchone()[0]
    return client, ids


@pytest.mark.parametrize(
    "sql",
    [
        "insert into profile_need (profile_version_id, need_code, value) values (%(version)s, 'x', 'y')",
        "insert into profile_language (profile_version_id, language_code) values (%(version)s, 'TAMIL')",
        "insert into profile_service_type (profile_version_id, category_code) "
        "values (%(version)s, 'NURSING_HOME')",
        "insert into recommendation_item (run_id, service_id, result_group, rank, service_snapshot, score, "
        "score_breakdown, home_boost) "
        "select %(run)s, id, 'confirmed', 0, '{}', 1, '{}', 0 from service limit 1",
        "insert into item_reason (item_id, position, reason_code, kind) "
        "values (%(item)s, 99, 'VERIFIED_ON', 'info')",
        "insert into consent_record (account_id, consent_type, policy_version, given_at) "
        "values (%(user)s, 'general', '1', '2020-01-01')",
        "insert into care_profile_version (care_recipient_id, version_no, schema_version, is_current, "
        "postcode, created_at) select care_recipient_id, 99, '1', false, postcode, now() "
        "from care_profile_version where id = %(version)s",
        "update consent_record set withdrawn_at = '2020-01-01' where account_id = %(user)s",
    ],
)
def test_history_cannot_be_rewritten(owner, conn, sql):
    _, ids = owner
    become(conn, ids["user"])
    with pytest.raises(DENIED):
        conn.execute(sql, ids)


def test_a_withdrawn_consent_stays_withdrawn(owner, conn):
    client, ids = owner
    body = {"purpose": "home_photo", "notice_version": "1", "granted": False}
    assert client.post("/v1/consents", json=body).status_code == 201
    become(conn, ids["user"])
    undo = "update consent_record set withdrawn_at = null where consent_type = 'home_media'"
    assert conn.execute(undo).rowcount == 0
    assert conn.execute("select status from consent_record where consent_type = 'home_media'").fetchall() == [
        ("withdrawn",)
    ]


def test_deleting_an_assessment_keeps_saved_results(owner, conn):
    client, ids = owner
    before = client.get("/v1/recommendations/current").json()
    become(conn, ids["user"])
    assert conn.execute("delete from assessment where id = %(assessment)s", ids).rowcount == 1
    assert conn.execute("select count(*) from run_concern where run_id = %(run)s", ids).fetchone() == (1,)
    assert client.get("/v1/recommendations/current").json() == before


def test_rows_cannot_point_at_another_caregivers(owner, sign_in, conn):  # noqa: F811
    _, ids = owner
    other = sign_in()
    r = other.post("/v1/assessments", data={"room_type": "BATHROOM"}, files=[("photos", photo())]).json()
    mine = {"user": other.headers["X-Test-User"], "my_assessment": r["assessment_id"]}
    become(conn, mine["user"])
    mine["my_room"] = conn.execute("select id from room").fetchone()[0]
    for sql in (
        "insert into recommendation_run (account_id, profile_version_id, config_version_id, "
        "algorithm_version, approved_categories) "
        "select %(user)s, %(version)s, id, '1', '{}' from ranking_config_version limit 1",
        "insert into concern (room_id, assessment_id, hazard_code, source, status) "
        "values (%(my_room)s, %(assessment)s, 'TRIP_RUG', 'manual', 'confirmed')",
        "insert into detection (assessment_id, object_class, confidence, region, concern_id) "
        "values (%(my_assessment)s, 'x', 0.5, '{}', %(concern)s)",
    ):
        with pytest.raises(DENIED):
            conn.execute(sql, ids | mine)


def test_deleting_the_account_leaves_nothing(owner, conn):
    _, ids = owner
    conn.execute("delete from auth.users where id = %(user)s", ids)
    for table, column, key in (
        ("caregiver_account", "id", "user"),
        ("care_profile_version", "id", "version"),
        ("recommendation_run", "id", "run"),
        ("assessment", "id", "assessment"),
        ("concern", "id", "concern"),
    ):
        sql = f"select count(*) from {table} where {column} = %s"
        assert conn.execute(sql, [ids[key]]).fetchone() == (0,), table


# Loading the seed files again -----------------------------------------------


def seed(name):
    return (REPO_ROOT / "db/seed" / name).read_text(encoding="utf-8")


@pytest.fixture
def scratch(conn):
    """Everything a seed test does is rolled back."""
    conn.autocommit = False
    yield conn
    conn.rollback()


def load(conn, name):
    conn.execute(seed(name).replace("\nbegin;\n", "\n").replace("\ncommit;\n", "\n"))


def test_loading_demo_services_again_keeps_saved_results(owner, conn):
    client, ids = owner
    before = client.get("/v1/recommendations/current").json()
    conn.execute("insert into shortlist_item (account_id, service_id) values (%(user)s, %(service)s)", ids)
    conn.execute(
        "insert into feedback (item_id, account_id, rating) values (%(item)s, %(user)s, 'useful')", ids
    )
    conn.execute(seed("seed.sql"))
    assert client.get("/v1/recommendations/current").json() == before
    for table in ("shortlist_item", "feedback"):
        sql = f"select count(*) from {table} where account_id = %(user)s"
        assert conn.execute(sql, ids).fetchone() == (1,), table


def test_a_new_ranking_version_replaces_the_active_one(scratch):
    scratch.execute("update ranking_config_version set version_no = version_no + 100")  # as if loaded before
    load(scratch, "seed_base.sql")
    found = scratch.execute("select version_no < 100, is_active from ranking_config_version order by 1")
    assert found.fetchall() == [(False, False), (True, True)]


def test_demo_services_do_not_come_back_once_removed(scratch):
    load(scratch, "seed_real.sql")
    scratch.execute("delete from recommendation_run")
    scratch.execute("delete from service where is_demo")
    with pytest.raises(psycopg.errors.RaiseException, match="only real services"):
        load(scratch, "seed.sql")


def test_loading_real_services_again_keeps_what_the_database_decided(scratch):
    load(scratch, "seed_real.sql")
    ids = [
        r[0]
        for r in scratch.execute(
            "select id from service where not is_demo and verification_status = 'verified' limit 4"
        )
    ]
    retired, stale, checked_later, checked_before = ids
    change = "update service set {} where id = %s"
    scratch.execute(change.format("availability = 'retired'"), [retired])
    scratch.execute(change.format("verification_status = 'stale'"), [stale])
    scratch.execute(change.format("last_verified_at = '2030-01-01'"), [checked_later])
    scratch.execute(
        change.format("verification_status = 'stale', last_verified_at = '2020-01-01'"), [checked_before]
    )
    load(scratch, "seed_real.sql")
    state = (
        "select availability, verification_status, last_verified_at::date::text from service where id = %s"
    )
    found = [scratch.execute(state, [i]).fetchone() for i in ids]
    assert found[0][:2] == ("retired", "verified")
    assert found[1][:2] == ("active", "stale")
    assert found[2][2] in ("2029-12-31", "2030-01-01")
    assert found[3][:2] == ("active", "verified")  # the file has a newer check


def test_a_service_the_file_does_not_verify_is_hidden_again(scratch):
    load(scratch, "seed_real.sql")
    held = "select id from service where not is_demo and verification_status = 'unverified' limit 1"
    one = scratch.execute(held).fetchone()
    scratch.execute(
        "update service set verification_status = 'verified', last_verified_at = now() where id = %s", one
    )
    load(scratch, "seed_real.sql")
    status = "select verification_status from service where id = %s"
    assert scratch.execute(status, one).fetchone() == ("unverified",)
