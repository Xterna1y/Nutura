"""Saves the hand-picked photos in db/seed/service_photos.json to the database."""

import json
from pathlib import Path
from typing import Any

from psycopg.types.json import Jsonb

FILE = Path(__file__).resolve().parents[1] / "db/seed/service_photos.json"


def save(conn: Any, places: dict[str, Any]) -> list[str]:
    """The file is the full list, so a place that was taken out of it loses its photos."""
    out = []
    for service_id, place in places.items():
        done = conn.execute(
            "update service set photos = %s where id = %s", [Jsonb(place["photos"]), service_id]
        )
        found = f"{len(place['photos'])} photos" if done.rowcount else "NOT FOUND"
        out.append(f"{found}: {place['name']}")
    conn.execute(
        "update service set photos = '[]' where photos <> '[]' and id <> all(%s::uuid[])", [[*places]]
    )
    return out


def load() -> dict[str, Any]:
    return json.loads(FILE.read_text(encoding="utf-8"))
