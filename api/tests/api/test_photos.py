"""Photos from Google. No test here calls Google."""

import io
import json
import urllib.error

import pytest

from app.core.config import get_settings
from app.modules.directory import photos, seed_loader

PLACE = {
    "photos": [
        {
            "name": "places/g1/photos/p1",
            "authorAttributions": [{"displayName": "Aina", "uri": "//maps.google.com/maps/contrib/1"}],
        }
    ]
}
MEDIA = {"photoUri": "https://lh3.googleusercontent.com/x"}
SHOWN = {
    "url": MEDIA["photoUri"],
    "credits": [{"name": "Aina", "url": "https://maps.google.com/maps/contrib/1"}],
}


@pytest.fixture
def google(monkeypatch):
    """Answers like Google and notes each request."""
    asked = []

    def urlopen(request, timeout):
        assert request.get_header("X-goog-api-key") == "test-key" and "test-key" not in request.full_url
        asked.append(request.full_url)
        return io.BytesIO(json.dumps(MEDIA if "/media" in request.full_url else PLACE).encode())

    monkeypatch.setattr(photos.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(get_settings(), "google_maps_api_key", "test-key")
    monkeypatch.setattr(photos, "_used", {})
    return asked


@pytest.fixture
def service_id(monkeypatch):
    row = {**seed_loader.services("demo")[0], "google_place_id": "g1"}
    monkeypatch.setattr(seed_loader, "services", lambda source: [row])
    return row["id"]


def test_photo_and_credit(google, client, service_id):
    r = client.get(f"/v1/services/{service_id}/photo")
    assert r.status_code == 200 and r.json() == SHOWN
    assert len(google) == 2


def test_no_photo_without_a_key_or_a_place(google, monkeypatch):
    assert photos.photo(None) is None
    monkeypatch.setattr(get_settings(), "google_maps_api_key", "")
    assert photos.photo("g1") is None
    assert not google


def test_the_daily_limit_stops_paid_requests(google, monkeypatch):
    monkeypatch.setattr(get_settings(), "google_photos_per_day", 2)
    assert [photos.photo("g1") is not None for _ in range(3)] == [True, True, False]
    assert sum("/media" in x for x in google) == 2


def test_a_fault_at_google_shows_no_photo(google, monkeypatch, client, service_id):
    def refuse(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 403, "over quota", {}, None)

    monkeypatch.setattr(photos.urllib.request, "urlopen", refuse)
    r = client.get(f"/v1/services/{service_id}/photo")
    assert r.status_code == 200 and r.json() is None
