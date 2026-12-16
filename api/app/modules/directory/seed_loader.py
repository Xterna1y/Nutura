"""Reads db/seed/*.csv. Used by memory mode, the tests and scripts/build_seed.py."""

import csv
import math
import uuid
from datetime import date, timedelta
from functools import lru_cache
from typing import Any

from app.core.config import REPO_ROOT

SEED_DIR = REPO_ROOT / "db" / "seed"
NAMESPACE = uuid.UUID("5b1d1f5e-6f0e-4c39-9d5f-5f2f6c1d7a10")


def _list(text: str) -> list[str]:
    return [x for x in text.split("|") if x]


def _rule(text: str) -> dict[str, Any]:
    """ "income:in:B40|M40" or "citizenship:unknown"."""
    attribute, operator, *value = text.split(":")
    return {"attribute": attribute, "operator": operator, "value": _list(value[0]) if value else []}


@lru_cache
def postcodes() -> dict[str, dict[str, Any]]:
    with open(SEED_DIR / "postcode_centroids.csv", encoding="utf-8") as f:
        return {
            r["postcode"]: {**r, "lat": float(r["lat"]), "lng": float(r["lng"])} for r in csv.DictReader(f)
        }


@lru_cache
def services() -> list[dict[str, Any]]:
    out = []
    with open(SEED_DIR / "services.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            place = postcodes()[r["postcode"]]
            out.append(
                {
                    "id": str(uuid.uuid5(NAMESPACE, "service:" + r["key"])),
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
                        )
                    },
                    "stages_served": _list(r["stages_served"]) or None,
                    "languages": _list(r["languages"]),
                    "schedule": _list(r["schedule"]),
                    "cost_min": float(r["cost_min"]) if r["cost_min"] else None,
                    "cost_max": float(r["cost_max"]) if r["cost_max"] else None,
                    "cost_unit": r["cost_unit"] or "unknown",
                    "subsidy_accepted": r["subsidy_accepted"] == "yes",
                    "rules": [_rule(x) for x in r["rules"].split(";") if x],
                    "coverage": _list(r["coverage"]),
                    "status": "active",
                    "verification_status": "verified",
                    # Stored as an age so the demo data never goes stale by itself.
                    "verified_days_ago": int(r["verified_days_ago"]),
                    "source_type": "demo",
                    "source_url": None,
                    "is_demo": True,
                }
            )
    return out


def verified_on(row: dict[str, Any]) -> date:
    return date.today() - timedelta(days=row["verified_days_ago"])


def distance_km(a: dict[str, Any], b: dict[str, Any]) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (a["lat"], a["lng"], b["lat"], b["lng"]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(h))
