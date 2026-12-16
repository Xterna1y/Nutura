"""What to offer when nothing matches. Nothing here is applied without the caregiver's permission."""

from collections.abc import Callable, Iterable

from app.domain.engine.types import RankingConfig, RelaxationOption
from app.domain.profile import MatchingProfile

# (approved categories, relaxed distance) -> number of services that would be shown
Count = Callable[[frozenset[str], int | None], int]


def relaxation_options(
    p: MatchingProfile,
    approved: frozenset[str],
    related: Iterable[str],
    config: RankingConfig,
    relaxed_km: int | None,
    count: Count,
) -> tuple[RelaxationOption, ...]:
    options: list[RelaxationOption] = []
    if p.distance_limit_km != "ANY":
        current = max(p.distance_limit_km, relaxed_km or 0)
        for km in config.parameters["relax_steps_km"]:
            if km > current and (found := count(approved, km)):
                options.append(RelaxationOption("DISTANCE", found, distance_limit_km=km))
                break
    for category in related:
        if found := count(approved | {category}, relaxed_km):
            options.append(RelaxationOption("CATEGORY", found, category=category))
    return tuple(options)
