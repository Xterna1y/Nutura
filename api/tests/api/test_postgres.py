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
        conn.execute("update service set status = 'retired' where is_demo")
        yield conn
        conn.execute("update service set status = 'active' where is_demo")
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
        assert len(tables) == 22 and all(on for _, on in tables)

        def become(user):
            conn.execute("reset role")
            conn.execute("select set_config('request.jwt.claims', %s, false)", [f'{{"sub": "{user}"}}'])
            conn.execute("set role authenticated")

        become(stranger)
        for table in ("profile_version", "recommendation_run", "recommendation_item", "consent_record"):
            assert conn.execute(f"select count(*) from {table}").fetchone() == (0,)
        conn.commit()
        become(client.headers["X-Test-User"])
        assert conn.execute("select count(*) from profile_version").fetchone() == (1,)
        conn.commit()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("update profile_version set matching_profile = '{}'")
        conn.rollback()
