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
from app.core.config import Settings, get_settings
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
        assert len(tables) == 21 and all(on for _, on in tables)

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
