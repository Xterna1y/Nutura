"""One photo of a place, from Google. Google does not allow keeping photos, so each view asks again.

Opening a service with a matched place uses one photo request. Google gives 1,000 free a month.
"""

import json
import threading
import urllib.request
from datetime import date
from typing import Any
from urllib.parse import quote

from app.core.config import get_settings
from app.modules.directory.schemas import PhotoCredit, ServicePhoto

BASE = "https://places.googleapis.com/v1/"
_lock = threading.Lock()
_used: dict[date, int] = {}


def _get(path: str, fields: str = "") -> dict[str, Any]:
    headers = {"X-Goog-Api-Key": get_settings().google_maps_api_key}
    if fields:
        headers["X-Goog-FieldMask"] = fields
    with urllib.request.urlopen(urllib.request.Request(BASE + path, headers=headers), timeout=5) as r:
        found: dict[str, Any] = json.load(r)
        return found


def _may_ask() -> bool:
    """Counts photo requests, so a fault or a busy day cannot run up a bill. Starts again on restart."""
    today = date.today()
    with _lock:
        used = _used.get(today, 0)
        if used >= get_settings().google_photos_per_day:
            return False
        _used.clear()
        _used[today] = used + 1
        return True


def _https(url: str) -> str:
    return "https:" + url if url.startswith("//") else url


def photo(place_id: str | None) -> ServicePhoto | None:
    """None whenever there is nothing to show. A missing photo must never break the page."""
    if not place_id or not get_settings().google_maps_api_key:
        return None
    try:
        photos = _get(f"places/{quote(place_id, safe='')}", "photos").get("photos", [])
        if not photos or not _may_ask():
            return None
        found = _get(f"{photos[0]['name']}/media?maxWidthPx=800&skipHttpRedirect=true")
        credits = photos[0].get("authorAttributions", [])
        return ServicePhoto(
            url=_https(found["photoUri"]),
            credits=[
                PhotoCredit(name=c.get("displayName", ""), url=_https(c.get("uri", ""))) for c in credits
            ],
        )
    except (OSError, ValueError, KeyError):
        return None
