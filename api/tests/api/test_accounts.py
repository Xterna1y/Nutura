"""Deleted accounts, and withdrawing consent in both data modes."""

import psycopg
import pytest

from tests.api.test_postgres import DATABASE_URL, pytestmark, sign_in  # noqa: F401

needs_database, pytestmark = pytestmark, []


@needs_database
def test_a_deleted_account_has_to_sign_in_again(sign_in, client):  # noqa: F811
    deleted = sign_in()
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("delete from auth.users where id = %s", [deleted.headers["X-Test-User"]])
    refused = client.get("/v1/recommendations/current", headers={"Authorization": "Bearer wrong"})
    body = {"purpose": "general", "notice_version": "1", "granted": True}
    for r in (deleted.get("/v1/recommendations/current"), deleted.post("/v1/consents", json=body)):
        assert (r.status_code, r.json()) == (401, refused.json())
        assert r.json()["error"]["code"] == "UNAUTHORIZED"


@pytest.fixture(params=["memory", pytest.param("postgres", marks=needs_database)])
def caregiver(request):
    """Has given general consent."""
    if request.param == "memory":
        return request.getfixturevalue("client")
    return request.getfixturevalue("sign_in")()


def consent(client, granted, purpose="general", version="1"):
    body = {"purpose": purpose, "notice_version": version, "granted": granted}
    return client.post("/v1/consents", json=body)


def test_withdrawing_twice_changes_nothing(caregiver):
    consent(caregiver, False)
    assert consent(caregiver, True, version="2").json()["withdrawn_at"] is None
    first, second = consent(caregiver, False), consent(caregiver, False, version="3")
    assert (first.status_code, second.status_code) == (201, 201)
    assert first.json()["withdrawn_at"] and first.json()["notice_version"] == "2"
    assert second.json() == first.json()


def test_withdrawing_a_consent_never_given_is_not_found(client):
    assert consent(client, False, "home_photo").status_code == 404


@needs_database
def test_withdrawing_a_consent_never_given_is_not_found_in_postgres(sign_in):  # noqa: F811
    caregiver = sign_in()
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute(
            "delete from consent_record where account_id = %s and consent_type = 'home_media'",
            [caregiver.headers["X-Test-User"]],
        )
    assert consent(caregiver, False, "home_photo").status_code == 404
