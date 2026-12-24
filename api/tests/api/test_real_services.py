"""The real services in db/seed/services_real.csv, through the real endpoints."""

from datetime import date

import pytest

from app.core import codes
from app.core.config import get_settings
from app.modules.directory import seed_loader
from tests.api.test_flow import recommend, save

REAL = seed_loader.services("real")
UNVERIFIED = {s["id"] for s in REAL if s["verification_status"] == "unverified"}


@pytest.fixture
def real(monkeypatch):
    monkeypatch.setattr(get_settings(), "seed_services", "real")


def test_real_rows_keep_their_own_source_and_date():
    assert len(REAL) == 20 and len(UNVERIFIED) == 5
    for s in REAL:
        assert not s["is_demo"] and s["source_url"].startswith("https://")
        expected = None if s["id"] in UNVERIFIED else date(2026, 12, 24)
        assert seed_loader.verified_on(s) == expected


def test_demo_rows_are_unchanged():
    assert all(s["is_demo"] and seed_loader.verified_on(s) for s in seed_loader.services())


def test_a_row_without_postcode_must_come_to_the_home():
    row = {"key": "x", "postcode": "", "home_based": "", "coverage": "KLANG"}
    with pytest.raises(ValueError, match="needs a postcode"):
        seed_loader._place(row)


def test_unverified_services_are_shown_only_under_to_check(real, client, example):
    # No distance limit and every category, so nearly everything can appear.
    answers = {**example, "distance_limit_km": "ANY", "income_band": "B40"}
    run = recommend(client, save(client, answers), codes.category_codes())
    confirmed = {i["service_id"] for i in run["confirmed"]}
    to_check = {i["service_id"]: i for i in run["unconfirmed"]}
    assert confirmed and not confirmed & UNVERIFIED
    assert UNVERIFIED <= to_check.keys()
    for i in UNVERIFIED:
        assert to_check[i]["service"]["last_verified_at"] is None
        assert "UNKNOWN_VERIFICATION" in [r["code"] for r in to_check[i]["reasons"]]
        assert client.get(f"/v1/services/{i}").json()["last_verified_at"] is None
    assert None in {to_check[i]["distance_km"] for i in UNVERIFIED}
