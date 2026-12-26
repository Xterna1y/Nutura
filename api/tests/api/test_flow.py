"""The demo flow from sign in to a home check, through the real endpoints."""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import Settings
from app.main import app

APPROVED = ["DAY_CARE", "RESPITE", "REHAB"]


def save(client, profile) -> str:
    r = client.post("/v1/profile/versions", json=profile)
    assert r.status_code == 201, r.text
    return r.json()["profile_version_id"]


def recommend(client, version, approved=APPROVED, **extra):
    r = client.post(
        "/v1/recommendations", json={"profile_version_id": version, "approved_categories": approved, **extra}
    )
    assert r.status_code == 201, r.text
    return r.json()


def names(items):
    return [i["service"]["name_en"] for i in items]


def test_health_needs_no_sign_in():
    assert TestClient(app).get("/v1/health").json()["status"] == "ok"


def test_sign_in_and_consent_are_required(example):
    guest = TestClient(app)
    r = guest.post("/v1/profile/versions", json=example)
    assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHORIZED"
    new = TestClient(app, headers={"Authorization": "Bearer dev:new@example.com"})
    r = new.post("/v1/profile/versions", json=example)
    assert r.status_code == 403 and r.json()["error"]["code"] == "CONSENT_REQUIRED"


def test_profile_errors_name_each_field(client, example):
    bad = {**example, "area": {"postcode": "10000"}, "mobility": "FLYING", "languages": []}
    body = client.post("/v1/profile/versions", json=bad).json()["error"]
    assert body["code"] == "VALIDATION_FAILED"
    assert {(f["field"], f["code"]) for f in body["fields"]} == {
        ("postcode", "POSTCODE_NOT_IN_AREA"),
        ("mobility", "UNKNOWN_OPTION"),
        ("languages", "REQUIRED"),
    }


def test_hidden_questions(client, example):
    # Q4 is skipped for equipment-only requests. Q15 and Q16 are skipped without a diagnosis.
    example.update(categories_sought=["EQUIPMENT_HOME_MOD"], schedule_slots=[], diagnosis_status="WORRIED")
    example.pop("referral_status")
    save(client, example)


def test_memory_clinic_asks_for_referral(client, example):
    # A memory clinic needs a referral letter, so Q15 is asked even without a diagnosis.
    example.update(categories_sought=["MEMORY_CLINIC"], schedule_slots=[], diagnosis_status="WORRIED")
    example.pop("referral_status")
    r = client.post("/v1/profile/versions", json=example)
    assert r.status_code == 422
    assert {(f["field"], f["code"]) for f in r.json()["error"]["fields"]} == {("referral_status", "REQUIRED")}


def test_recommendations(client, example):
    run = recommend(client, save(client, example))
    assert run["status"] == "current"
    assert run["confirmed"] and run["unconfirmed"]
    shown = names(run["confirmed"]) + names(run["unconfirmed"])
    assert not any("Harapan" in n for n in shown)  # RM5,000 or less only, and this profile is above that
    assert [i["rank"] for i in run["confirmed"]] == list(range(1, len(run["confirmed"]) + 1))
    assert all(i["service"]["is_demo"] for i in run["confirmed"])
    assert client.get("/v1/recommendations/current").json() == run

    detail = client.get(f"/v1/services/{run['unconfirmed'][0]['service_id']}").json()
    assert detail["unknown_fields"]


def test_low_income_service_appears_for_low_income(client, example):
    run = recommend(client, save(client, {**example, "income_band": "RM5000_OR_LESS"}))
    assert any("Harapan" in n for n in names(run["confirmed"]))


def test_unknown_wheelchair_access_goes_to_check(client, example):
    run = recommend(client, save(client, {**example, "mobility": "WHEELCHAIR"}))
    cahaya = next(i for i in run["unconfirmed"] if "Cahaya" in i["service"]["name_en"])
    assert "UNKNOWN_ACCESS" in [r["code"] for r in cahaya["reasons"]]


def test_sought_categories_cannot_be_left_out(client, example):
    body = {"profile_version_id": save(client, example), "approved_categories": ["REHAB"]}
    assert client.post("/v1/recommendations", json=body).status_code == 422


def test_refreshing_after_new_answers_uses_the_new_answers(client, example):
    old = recommend(client, save(client, example))
    changed = example | {"categories_sought": ["HOME_CARE"]}
    new = client.post("/v1/profile/versions", json=changed).json()["profile_version_id"]
    # The app refreshes with what the old result says.
    body = {k: old[k] for k in ("profile_version_id", "approved_categories")}
    found = client.post("/v1/recommendations", json=body).json()
    assert (found["status"], found["profile_version_id"]) == ("current", new)
    assert set(found["approved_categories"]) == {*old["approved_categories"], "HOME_CARE"}


def test_saving_new_answers_marks_the_run_outdated(client, example):
    recommend(client, save(client, example))
    save(client, example)
    assert client.get("/v1/recommendations/current").json()["status"] == "outdated"


def test_people_cannot_see_each_other(client, example):
    version = save(client, example)
    recommend(client, version)
    other = TestClient(app, headers={"Authorization": "Bearer dev:other@example.com"})
    assert other.get("/v1/recommendations/current").status_code == 404
    body = {"profile_version_id": version, "approved_categories": APPROVED}
    assert other.post("/v1/recommendations", json=body).status_code == 404


def photo(brightness: float = 1.0) -> tuple[str, bytes, str]:
    """A detailed grey photo that passes the quality check. Lower brightness makes it dim or dark."""
    out = io.BytesIO()
    noise = Image.effect_noise((400, 300), 60).point(lambda v: v * brightness)
    noise.convert("RGB").save(out, "JPEG")
    return ("bath.jpg", out.getvalue(), "image/jpeg")


def test_home_check_boosts_after_refresh(client, example):
    before = recommend(client, save(client, example))
    data = {"room_type": "BATHROOM"}
    assert client.post("/v1/assessments", data=data, files=[("photos", photo())]).status_code == 403
    client.post("/v1/consents", json={"purpose": "home_photo", "notice_version": "1", "granted": True})

    r = client.post("/v1/assessments", data=data, files=[("photos", photo())])
    assert r.status_code == 201, r.text
    concern = r.json()["concerns"][0]
    assert (concern["concern_code"], concern["status"]) == ("NO_GRAB_BAR", "potential")
    assert client.get("/v1/recommendations/current").json()["status"] == "current"

    client.patch(f"/v1/concerns/{concern['id']}", json={"action": "confirm"})
    assert client.get("/v1/recommendations/current").json()["status"] == "outdated"

    after = recommend(client, before["profile_version_id"])
    old = {i["service_id"]: i["display_score"] for i in before["confirmed"] + before["unconfirmed"]}
    new = {i["service_id"]: i for i in after["confirmed"] + after["unconfirmed"]}
    assert old.keys() == new.keys()
    assert all(new[k]["display_score"] >= v for k, v in old.items())
    boosted = [i for i in new.values() if i["boost"] > 0]
    assert boosted and all(i["reasons"][0]["code"] == "BOOST_HOME_CONCERN" for i in boosted)
    assert {"code": "EQUIPMENT_HOME_MOD", "because": "BOOST_HOME_CONCERN"} in after["suggested_categories"]


def test_manual_report_starts_confirmed(client):
    client.post("/v1/consents", json={"purpose": "home_photo", "notice_version": "1", "granted": True})
    r = client.post(
        "/v1/assessments", data={"room_type": "STAIRS", "manual_concerns": ["STAIRS_NO_HANDRAIL"]}
    )
    assert r.json()["concerns"][0]["status"] == "confirmed"


def test_rejects_a_file_that_is_not_a_photo(client):
    client.post("/v1/consents", json={"purpose": "home_photo", "notice_version": "1", "granted": True})
    files = [("photos", ("x.jpg", b"hello", "image/jpeg"))]
    assert client.post("/v1/assessments", data={"room_type": "KITCHEN"}, files=files).status_code == 422


def test_dev_sign_in_cannot_guard_a_real_database():
    with pytest.raises(ValueError, match="AUTH_MODE=supabase"):
        Settings(_env_file=None, data_mode="postgres", auth_mode="dev", database_url="postgres://x")


def test_photo_problems_are_reported_by_photo(client):
    client.post("/v1/consents", json={"purpose": "home_photo", "notice_version": "1", "granted": True})
    dark = [("photos", photo(brightness=0.1))]
    body = client.post("/v1/assessments", data={"room_type": "BATHROOM"}, files=dark).json()["error"]
    assert body["fields"] == [{"field": "photos.0", "code": "TOO_DARK"}]

    both = [("photos", photo(brightness=0.1)), ("photos", photo())]
    r = client.post("/v1/assessments", data={"room_type": "BATHROOM"}, files=both)
    assert r.status_code == 201, r.text
    result = r.json()
    assert result["status"] == "partial"
    assert [p["problem"] for p in result["photos"]] == ["TOO_DARK", None]
    assert [c["concern_code"] for c in result["concerns"]] == ["NO_GRAB_BAR"]


def test_a_dim_room_may_need_better_lighting(client):
    client.post("/v1/consents", json={"purpose": "home_photo", "notice_version": "1", "granted": True})
    r = client.post("/v1/assessments", data={"room_type": "KITCHEN"}, files=[("photos", photo(0.5))])
    assert [(c["concern_code"], c["status"]) for c in r.json()["concerns"]] == [("LOW_LIGHT", "potential")]


def test_new_hazards_can_be_reported_by_hand(client):
    client.post("/v1/consents", json={"purpose": "home_photo", "notice_version": "1", "granted": True})
    data = {"room_type": "KITCHEN", "manual_concerns": ["FIRE_RISK", "ITEMS_IN_REACH"]}
    r = client.post("/v1/assessments", data=data)
    assert [c["status"] for c in r.json()["concerns"]] == ["confirmed", "confirmed"]
