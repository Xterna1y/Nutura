"""The real services in db/seed/services_real.csv, through the real endpoints."""

from datetime import date

import pytest

from app.core import codes
from app.core.config import get_settings
from app.modules.directory import seed_loader
from app.modules.directory.repository import MemoryDirectory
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


def test_unverified_services_are_never_shown(real, client, example):
    # No distance limit and every category, so nearly everything can appear.
    answers = {**example, "distance_limit_km": "ANY", "income_band": "RM5000_OR_LESS"}
    run = recommend(client, save(client, answers), codes.category_codes())
    shown = {i["service_id"] for group in ("confirmed", "unconfirmed") for i in run[group]}
    assert shown and not shown & UNVERIFIED
    for i in UNVERIFIED:
        assert client.get(f"/v1/services/{i}").status_code == 404


@pytest.mark.parametrize(
    "gap",
    [
        {"status": "retired"},
        {"status": "draft"},
        {"verification_status": "stale"},
        {"description_en": ""},
        {"phone": None, "whatsapp": None, "website": None},
    ],
)
def test_inactive_or_incomplete_services_are_not_candidates(real, monkeypatch, gap):
    row = next(s for s in REAL if s["verification_status"] == "verified")
    for change, expected in (({}, 1), (gap, 0)):
        monkeypatch.setattr(seed_loader, "services", lambda source, c=change: [{**row, **c}])
        assert len(MemoryDirectory().candidates("47301")) == expected
