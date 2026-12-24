"""Collects the inputs, calls the engine and stores the result."""

from dataclasses import asdict
from datetime import date
from typing import Any

from app.core import codes
from app.core.db import Row, Session
from app.core.errors import AppError, FieldError, not_found
from app.domain.engine.filters import distance_limit
from app.domain.engine.pipeline import ALGORITHM_VERSION, recommend
from app.domain.engine.types import Item, Reference
from app.domain.profile import MatchingProfile
from app.modules.directory.repository import directory_repository
from app.modules.directory.service import to_engine, to_summary
from app.modules.home.repository import home_repository
from app.modules.profile.repository import profile_repository
from app.modules.recommendations.repository import recommendation_repository
from app.modules.recommendations.schemas import PlaceToCall, RecommendationIn, RunOut


def reference() -> Reference:
    return Reference(
        concern_categories={c["code"]: tuple(c["categories"]) for c in codes.load("concerns")},
        suggestion_rules=codes.load("suggestions"),
    )


def to_call(session: Session, run: Row) -> list[PlaceToCall]:
    version = profile_repository(session).get_version(run["profile_version_id"])
    assert version is not None
    profile = MatchingProfile.model_validate(version["matching_profile"])
    max_km = distance_limit(profile, run["relaxed_distance_km"])
    found = directory_repository(session).to_call(profile.area.postcode, run["approved_categories"], max_km)
    return [
        PlaceToCall(
            service_id=r["id"],
            service=to_summary(r),
            also_provides=[c for c in r["also_provides"] if c in run["approved_categories"]],
            distance_km=round(r["distance_km"], 1),
            phone=r["phone"],
        )
        for r in found
    ]


def to_out(session: Session, run: Row) -> RunOut:
    keys = ("status", "profile_version_id", "approved_categories", "config_version", "algorithm_version")
    return RunOut(
        run_id=run["id"], **{k: run[k] for k in keys}, **run["result"], to_call=to_call(session, run)
    )


def create_run(session: Session, body: RecommendationIn) -> RunOut:
    profiles = profile_repository(session)
    version = profiles.get_version(str(body.profile_version_id))
    if version is None:
        raise not_found("Profile version")
    newest = profiles.current_version()
    if newest and newest["id"] != version["id"]:
        # Answers were saved since, maybe on another device. Results always use the newest ones, with the
        # service types those answers ask for.
        version = newest
        sought = newest["matching_profile"]["categories_sought"]
        body = body.model_copy(
            update={"approved_categories": list(dict.fromkeys([*body.approved_categories, *sought]))}
        )
    profile = MatchingProfile.model_validate(version["matching_profile"])
    if missing := set(profile.categories_sought) - set(body.approved_categories):
        raise AppError(
            422,
            "VALIDATION_FAILED",
            f"Categories the caregiver asked for are missing: {sorted(missing)}",
            [FieldError(field="approved_categories", code="MISSING_SOUGHT_CATEGORY")],
        )

    rows = {r["id"]: r for r in directory_repository(session).candidates(profile.area.postcode)}
    concerns = home_repository(session).active_concerns()
    runs = recommendation_repository(session)
    config = runs.active_config()

    result = recommend(
        profile=profile,
        services=[to_engine(r) for r in rows.values()],
        approved_categories=body.approved_categories,
        concerns=[c["concern_code"] for c in concerns],
        config=config,
        reference=reference(),
        today=date.today(),
        relaxed_distance_km=body.relaxed_distance_km,
    )

    def item_out(i: Item) -> dict[str, Any]:
        summary = to_summary(rows[i.service_id]).model_dump(mode="json")
        km = None if i.distance_km is None else round(i.distance_km, 1)
        return {**asdict(i), "distance_km": km, "service": summary}

    groups = {
        "confirmed": [item_out(i) for i in result.confirmed],
        "unconfirmed": [item_out(i) for i in result.unconfirmed],
    }
    run = {
        "profile_version_id": version["id"],
        "config_version": config.version,
        "algorithm_version": ALGORITHM_VERSION,
        "approved_categories": body.approved_categories,
        "relaxed_distance_km": body.relaxed_distance_km,
        "result": {
            **groups,
            "suggested_categories": [{"code": c, "because": b} for c, b in result.suggested_categories],
            "relaxation_options": [asdict(o) for o in result.relaxation_options],
        },
    }
    items = [{**i, "group": group} for group, found in groups.items() for i in found]
    runs.add_run(run, items, [c["id"] for c in concerns])
    # Read back, so this answer is exactly what GET /recommendations/current gives later.
    saved = runs.latest()
    assert saved is not None
    return to_out(session, saved)
