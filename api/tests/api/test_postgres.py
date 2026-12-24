"""Runs the same flow against a real Postgres with row-level security on.

Skipped unless TEST_DATABASE_URL points at a database prepared with supabase_shim.sql, the migrations
and seed.sql. CI does this on every push. Never point it at your Supabase project.
"""

import os
import time
import uuid

import jwt
import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core import db
from app.core.config import REPO_ROOT, Settings, get_settings
from app.core.db import get_pool
from app.main import app
from tests.api.test_flow import photo

DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="TEST_DATABASE_URL is not set")

SECRET = "a-test-secret-that-is-long-enough-for-hs256"
URL = "https://project.supabase.co"
APPROVED = ["DAY_CARE", "RESPITE", "REHAB", "EQUIPMENT_HOME_MOD"]


@pytest.fixture
def sign_in(monkeypatch):
    settings = Settings(
        _env_file=None,
        data_mode="postgres",
        auth_mode="supabase",
        database_url=DATABASE_URL,
        supabase_url=URL,
        supabase_jwt_secret=SECRET,
    )
    monkeypatch.setattr(db, "get_settings", lambda: settings)
    app.dependency_overrides[get_settings] = lambda: settings

    def _sign_in() -> TestClient:
        user = str(uuid.uuid4())
        with psycopg.connect(DATABASE_URL) as conn:
            conn.execute("insert into auth.users (id) values (%s)", [user])
        claims = {"sub": user, "aud": "authenticated", "iss": f"{URL}/auth/v1", "exp": time.time() + 600}
        client = TestClient(
            app, headers={"Authorization": "Bearer " + jwt.encode(claims, SECRET, algorithm="HS256")}
        )
        client.headers["X-Test-User"] = user
        for purpose in ("general", "home_photo"):
            body = {"purpose": purpose, "notice_version": "1", "granted": True}
            assert client.post("/v1/consents", json=body).status_code == 201
        return client

    yield _sign_in
    app.dependency_overrides.clear()
    get_pool().close()
    get_pool.cache_clear()


def run(client, example):
    version = client.post("/v1/profile/versions", json=example).json()["profile_version_id"]
    body = {"profile_version_id": version, "approved_categories": APPROVED}
    r = client.post("/v1/recommendations", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def shape(result):
    groups = ("confirmed", "unconfirmed")
    return [(g, i["service_id"], i["display_score"]) for g in groups for i in result[g]]


def test_same_results_as_memory_mode(sign_in, client, example):
    in_memory = run_memory(example)
    assert shape(run(sign_in(), example)) == in_memory


def run_memory(example):
    from datetime import date

    from app.core import codes
    from app.domain.engine.pipeline import recommend
    from app.domain.engine.types import RankingConfig
    from app.domain.profile import MatchingProfile
    from app.modules.directory.repository import MemoryDirectory
    from app.modules.directory.service import to_engine
    from app.modules.recommendations.service import reference

    services = [to_engine(r) for r in MemoryDirectory().candidates("47301")]
    config = RankingConfig(**codes.load("ranking_config"))
    r = recommend(MatchingProfile(**example), services, APPROVED, [], config, reference(), date.today())
    return [(g, i.service_id, i.display_score) for g in ("confirmed", "unconfirmed") for i in getattr(r, g)]


@pytest.fixture
def real_directory(monkeypatch):
    """Real services in the database, with the demo ones hidden. Puts everything back afterwards."""
    from app.modules.directory import seed_loader

    sql = (REPO_ROOT / "db/seed/seed_real.sql").read_text(encoding="utf-8")
    ids = [s["id"] for s in seed_loader.services("real")]
    monkeypatch.setattr(get_settings(), "seed_services", "real")
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        for _ in range(2):  # it must be safe to run again
            conn.execute(sql)
        conn.execute("update service set availability = 'retired' where is_demo")
        yield conn
        conn.execute("update service set availability = 'active' where is_demo")
        conn.execute(
            "delete from recommendation_run where id in "
            "(select run_id from recommendation_item where service_id = any(%s::uuid[]))",
            [ids],
        )
        conn.execute("delete from service where id = any(%s::uuid[])", [ids])
        conn.execute(
            "delete from provider p where not exists (select 1 from service where provider_id = p.id)"
        )


def test_real_services_match_memory_mode(real_directory, sign_in, example):
    example.update(distance_limit_km="ANY", income_band="B40", categories_sought=["DAY_CARE"])
    counts = "select verification_status, count(*) from service where not is_demo group by 1 order by 1"
    assert real_directory.execute(counts).fetchall() == [("unverified", 5), ("verified", 15)]
    client = sign_in()
    found = run(client, example)
    assert shape(found) == run_memory(example)
    shown = [i for group in ("confirmed", "unconfirmed") for i in found[group]]
    assert shown and all(i["service"]["last_verified_at"] for i in shown)
    unverified = "select id::text from service where not is_demo and verification_status = 'unverified'"
    for r in real_directory.execute(unverified).fetchall():
        assert client.get(f"/v1/services/{r[0]}").status_code == 404
    # The same service stops being recommended as soon as its contact or description is gone.
    gone = [shown[0]["service_id"]]
    before = real_directory.execute("select description_en from service where id = %s", gone).fetchone()
    real_directory.execute("update service set description_en = '' where id = %s", gone)
    with_gap = shape(run(client, example))
    real_directory.execute("update service set description_en = %s where id = %s", [before[0], *gone])
    assert gone[0] not in {x[1] for x in with_gap} and len(with_gap) == len(shown) - 1
    found = run(client, example)
    # Loading again keeps a caregiver's saved results.
    real_directory.execute((REPO_ROOT / "db/seed/seed_real.sql").read_text(encoding="utf-8"))
    assert client.get("/v1/recommendations/current").json() == found


def test_home_check_and_refresh(sign_in, example):
    client = sign_in()
    before = run(client, example)
    r = client.post("/v1/assessments", data={"room_type": "BATHROOM"}, files=[("photos", photo())])
    assert r.status_code == 201, r.text
    concern = r.json()["concerns"][0]["id"]
    assert client.patch(f"/v1/concerns/{concern}", json={"action": "confirm"}).status_code == 200
    assert client.get("/v1/recommendations/current").json()["status"] == "outdated"
    after = run(client, example)
    assert any(i["boost"] > 0 for i in after["confirmed"])
    assert client.get("/v1/recommendations/current").json() == after
    detail = client.get(f"/v1/services/{before['confirmed'][0]['service_id']}")
    assert detail.status_code == 200 and detail.json()["provider_name"]


def test_caregivers_cannot_reach_each_other(sign_in, example):
    first, second = sign_in(), sign_in()
    run(first, example)
    assert second.get("/v1/recommendations/current").status_code == 404


def test_row_level_security_in_the_database(sign_in, example):
    """Goes around the API: the database itself must refuse."""
    client = sign_in()
    run(client, example)
    stranger = str(uuid.uuid4())
    with psycopg.connect(DATABASE_URL) as conn:
        tables = conn.execute(
            "select relname, relrowsecurity from pg_class c join pg_namespace n on n.oid = c.relnamespace "
            "where nspname = 'public' and relkind = 'r' and relname <> 'spatial_ref_sys'"
        ).fetchall()
        assert len(tables) == 45 and all(on for _, on in tables)

        def become(user):
            conn.execute("reset role")
            conn.execute("select set_config('request.jwt.claims', %s, false)", [f'{{"sub": "{user}"}}'])
            conn.execute("set role authenticated")

        become(stranger)
        for table in ("care_profile_version", "recommendation_run", "recommendation_item", "consent_record"):
            assert conn.execute(f"select count(*) from {table}").fetchone() == (0,)
        conn.commit()
        become(client.headers["X-Test-User"])
        assert conn.execute("select count(*) from care_profile_version").fetchone() == (1,)
        conn.commit()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("update care_profile_version set postcode = '47301'")
        conn.rollback()


# Every table that holds a caregiver's rows, directly or through a parent (Figures 4.2, 4.3 and 4.5).
CAREGIVER_TABLES = [
    "caregiver_account",
    "consent_record",
    "profile_draft",
    "care_recipient",
    "care_profile_version",
    "profile_need",
    "profile_service_type",
    "profile_language",
    "recommendation_run",
    "recommendation_item",
    "item_reason",
    "run_concern",
    "shortlist_item",
    "feedback",
    "home_profile",
    "room",
    "assessment",
    "media_upload",
    "derived_media",
    "concern",
    "concern_event",
    "measurement",
    "fix",
    "detection",
]
# The curator console's tables and the drafts' sources. Nothing in the app may read them yet.
LOCKED_TABLES = [
    "curator",
    "service_verification",
    "import_batch",
    "import_row_error",
    "audit_change",
    "service_fact",
]


def test_no_caregiver_can_reach_another_caregivers_rows(sign_in, example):
    owner = sign_in()
    run(owner, example)
    r = owner.post("/v1/assessments", data={"room_type": "BATHROOM"}, files=[("photos", photo())])
    concern = r.json()["concerns"][0]["id"]
    assert owner.patch(f"/v1/concerns/{concern}", json={"action": "confirm"}).status_code == 200
    found = run(owner, example)  # this run counts the confirmed concern
    item_service = found["confirmed"][0]["service_id"]
    me = owner.headers["X-Test-User"]

    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:

        def become(user):
            conn.execute("reset role")
            conn.execute("select set_config('request.jwt.claims', %s, false)", [f'{{"sub": "{user}"}}'])
            conn.execute("set role authenticated")

        def one(sql, args=()):
            return conn.execute(sql, args).fetchone()

        room, assessment = one(
            "select r.id, a.id from room r join assessment a on a.room_id = r.id "
            "join home_profile h on h.id = r.home_profile_id where h.account_id = %s",
            [me],
        )
        version = one(
            "select v.id from care_profile_version v join care_recipient c on c.id = v.care_recipient_id "
            "where c.account_id = %s and v.is_current",
            [me],
        )[0]
        item = one(
            "select i.id from recommendation_item i join recommendation_run r on r.id = i.run_id "
            "where r.account_id = %s limit 1",
            [me],
        )[0]

        # The owner can add their own rows.
        become(me)
        conn.execute("insert into profile_draft (account_id, answers) values (%s, '{}')", [me])
        conn.execute(
            "insert into shortlist_item (account_id, service_id) values (%s, %s)", [me, item_service]
        )
        conn.execute(
            "insert into feedback (item_id, account_id, rating) values (%s, %s, 'useful')", [item, me]
        )
        upload = one(
            "insert into media_upload (room_id, assessment_id, storage_path, expires_at) "
            "values (%s, %s, 'x/y/z', now() + interval '30 days') returning id",
            [room, assessment],
        )[0]
        # The worker writes these with its own key, so caregivers cannot.
        conn.execute("reset role")
        conn.execute(
            "insert into derived_media (assessment_id, media_upload_id, kind, storage_path, expires_at) "
            "values (%s, %s, 'overlay', 'x/y/o', now())",
            [assessment, upload],
        )
        conn.execute(
            "insert into measurement (assessment_id, kind, value_cm) values (%s, 'doorway_width', 80)",
            [assessment],
        )
        conn.execute("insert into fix (concern_id, advice_code) values (%s, 'FIX_RUG')", [concern])

        become(me)
        for table in CAREGIVER_TABLES:
            assert one(f"select count(*) from {table}")[0] > 0, f"the owner sees nothing in {table}"

        stranger = sign_in().headers["X-Test-User"]
        become(stranger)
        for table in CAREGIVER_TABLES:
            mine = {"caregiver_account": 1, "consent_record": 2}.get(table, 0)
            assert one(f"select count(*) from {table}")[0] == mine, f"a stranger can read {table}"

        # Nor attach rows to the owner's.
        attempts = [
            (
                "insert into feedback (item_id, account_id, rating) values (%s, %s, 'useful')",
                [item, stranger],
            ),
            (
                "insert into profile_need (profile_version_id, need_code, value) values (%s, 'x', 'y')",
                [version],
            ),
            (
                "insert into profile_language (profile_version_id, language_code) values (%s, 'TAMIL')",
                [version],
            ),
            (
                "insert into item_reason (item_id, position, reason_code, kind) "
                "values (%s, 99, 'VERIFIED_ON', 'info')",
                [item],
            ),
            (
                "insert into concern (room_id, hazard_code, source, status) "
                "values (%s, 'TRIP_RUG', 'manual', 'confirmed')",
                [room],
            ),
            ("insert into media_upload (room_id, storage_path, expires_at) values (%s, 'a', now())", [room]),
            (
                "insert into detection (assessment_id, object_class, confidence, region) "
                "values (%s, 'x', 0.5, '{}')",
                [assessment],
            ),
            (
                "insert into concern_event (concern_id, to_status, actor) "
                "values (%s, 'dismissed', 'caregiver')",
                [concern],
            ),
            ("insert into shortlist_item (account_id, service_id) values (%s, %s)", [me, item_service]),
        ]
        for sql, args in attempts:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(sql, args)

        # Changes and deletes simply find nothing.
        assert conn.execute("update concern set status = 'dismissed' where id = %s", [concern]).rowcount == 0
        assert conn.execute("update profile_draft set current_step = 3").rowcount == 0
        assert conn.execute("delete from shortlist_item").rowcount == 0
        assert conn.execute("delete from media_upload where id = %s", [upload]).rowcount == 0
        assert conn.execute("update room set state = 'stale' where id = %s", [room]).rowcount == 0

        # History stays history, even for its owner.
        become(me)
        for sql in (
            "update care_profile_version set postcode = '47301'",
            "update profile_need set value = 'NO'",
            "update recommendation_item set rank = 1",
            "update consent_record set consent_type = 'general'",
        ):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(sql)

        for table in LOCKED_TABLES:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(f"select 1 from {table}")
        conn.execute("reset role")
        conn.execute("set role anon")
        for table in CAREGIVER_TABLES + LOCKED_TABLES + ["service", "postcode_area"]:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(f"select 1 from {table}")
        conn.execute("reset role")


def test_saved_answers_come_back_unchanged(sign_in, example):
    """The answers live in columns and child tables now. Reading them back gives the same profile."""
    client = sign_in()
    version = client.post("/v1/profile/versions", json=example).json()["profile_version_id"]
    with psycopg.connect(DATABASE_URL) as conn:
        back = conn.execute("select profile_answers(%s)", [version]).fetchone()[0]
    sort = lambda d: {k: sorted(v) if isinstance(v, list) else v for k, v in d.items()}  # noqa: E731
    assert sort(back) == sort(example)
