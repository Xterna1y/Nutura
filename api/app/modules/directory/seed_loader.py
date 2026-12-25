"""Reads db/seed/*.csv. Used by memory mode, the tests and scripts/build_seed.py.

services.csv       made-up demo services. The tests rely on them.
services_real.csv  real providers. Each row keeps its own source, status and verification date.
service_photos.json  photos on the providers' own websites, chosen by hand, by service id.
"""

import csv
import json
import math
import uuid
from datetime import date, timedelta
from functools import lru_cache
from typing import Any, Literal

from app.core.config import REPO_ROOT

Source = Literal["demo", "real"]
SEED_FILES: dict[Source, str] = {"demo": "services.csv", "real": "services_real.csv"}
SEED_DIR = REPO_ROOT / "db" / "seed"
# The sphere PostGIS uses: the mean radius of WGS 84.
EARTH_RADIUS_KM = (2 * 6378.137 + 6356.752314245179) / 3
NAMESPACE = uuid.UUID("5b1d1f5e-6f0e-4c39-9d5f-5f2f6c1d7a10")


def _list(text: str) -> list[str]:
    return [x for x in text.split("|") if x]


def _rule(text: str) -> dict[str, Any]:
    """ "income:in:RM5000_OR_LESS|RM5001_10000" or "citizenship:unknown"."""
    attribute, operator, *value = text.split(":")
    return {"attribute": attribute, "operator": operator, "value": _list(value[0]) if value else []}


@lru_cache
def postcodes() -> dict[str, dict[str, Any]]:
    with open(SEED_DIR / "postcode_centroids.csv", encoding="utf-8") as f:
        return {
            r["postcode"]: {**r, "lat": float(r["lat"]), "lng": float(r["lng"])} for r in csv.DictReader(f)
        }


def _place(r: dict[str, str]) -> dict[str, Any]:
    """Where the service is. A blank postcode is allowed only if it comes to the home."""
    if r["postcode"]:
        return postcodes()[r["postcode"]]
    if r["home_based"] == "yes" and r["coverage"]:
        return {"lat": None, "lng": None, "area_name": ""}
    raise ValueError(f"{r['key']}: needs a postcode, or home_based=yes with coverage")


def _provenance(r: dict[str, str], source: Source) -> dict[str, Any]:
    if source == "demo":
        return {
            "verification_status": "verified",
            # Stored as an age so the demo data never goes stale by itself.
            "verified_days_ago": int(r["verified_days_ago"]),
            "last_verified_at": None,
            "source_type": "demo",
            "source_url": None,
            "is_demo": True,
        }
    verified = r["verification_status"] == "verified"
    if verified != bool(r["last_verified_at"]):
        raise ValueError(f"{r['key']}: last_verified_at must be set for verified rows only")
    return {
        "verification_status": r["verification_status"],
        "verified_days_ago": None,
        "last_verified_at": date.fromisoformat(r["last_verified_at"]) if verified else None,
        "source_type": r["source_type"],
        "source_url": r["source_url"],
        "is_demo": False,
    }


@lru_cache
def photos() -> dict[str, dict[str, Any]]:
    return json.loads((SEED_DIR / "service_photos.json").read_text(encoding="utf-8"))


@lru_cache
def services(source: Source = "demo") -> list[dict[str, Any]]:
    out = []
    with open(SEED_DIR / SEED_FILES[source], encoding="utf-8") as f:
        for r in csv.DictReader(f):
            place = _place(r)
            service_id = str(uuid.uuid5(NAMESPACE, "service:" + r["key"]))
            out.append(
                {
                    "id": service_id,
                    "key": r["key"],
                    "provider_id": str(uuid.uuid5(NAMESPACE, "provider:" + r["provider"])),
                    "provider_name": r["provider"],
                    "phone": r["phone"] or None,
                    "whatsapp": r["whatsapp"] or None,
                    "website": r["website"] or None,
                    "name_en": r["name_en"],
                    "name_ms": r["name_ms"],
                    "description_en": r["description_en"],
                    "category_code": r["category_code"],
                    "also_provides": _list(r["also_provides"]),
                    "lat": place["lat"],
                    "lng": place["lng"],
                    "area_name": place["area_name"],
                    "address": r.get("address") or None,
                    "postcode": r["postcode"] or None,
                    "photos": photos().get(service_id, {}).get("photos", []),
                    "home_based": r["home_based"] == "yes",
                    **{
                        k: r[k] or "unknown"
                        for k in (
                            "step_free",
                            "transport",
                            "nursing_care",
                            "dementia_trained",
                            "secure_environment",
                            "personal_care",
                            "subsidy_accepted",
                        )
                    },
                    "stages_served": _list(r["stages_served"]) or None,
                    "languages": _list(r["languages"]),
                    "schedule": _list(r["schedule"]),
                    "cost_min": float(r["cost_min"]) if r["cost_min"] else None,
                    "cost_max": float(r["cost_max"]) if r["cost_max"] else None,
                    "cost_unit": r["cost_unit"] or "unknown",
                    "rules": [_rule(x) for x in r["rules"].split(";") if x],
                    "coverage": _list(r["coverage"]),
                    "status": "active",
                    **_provenance(r, source),
                }
            )
    return out


def verified_on(row: dict[str, Any]) -> date | None:
    """None means nobody has verified it."""
    if row["verified_days_ago"] is not None:
        return date.today() - timedelta(days=row["verified_days_ago"])
    return row["last_verified_at"]


def distance_km(a: dict[str, Any], b: dict[str, Any]) -> float | None:
    """None when the address of b is not known."""
    if b["lat"] is None:
        return None
    lat1, lng1, lat2, lng2 = map(math.radians, (a["lat"], a["lng"], b["lat"], b["lng"]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return EARTH_RADIUS_KM * 2 * math.asin(math.sqrt(h))
