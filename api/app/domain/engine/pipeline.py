"""The engine's only entry point: filter, group, score, boost, rank, explain. A pure function."""

import math
from collections.abc import Iterable, Sequence
from dataclasses import replace
from datetime import date

from app.domain.engine.boost import home_boost
from app.domain.engine.filters import run_filters
from app.domain.engine.reasons import build_reasons
from app.domain.engine.relax import relaxation_options
from app.domain.engine.scoring import combine, run_scoring
from app.domain.engine.types import Item, Outcome, RankingConfig, Reference, Result, Service
from app.domain.profile import MatchingProfile
from app.domain.rules import suggest

ALGORITHM_VERSION = "0.1.0"


def display_score(total: float) -> int:
    # Rounds .5 up. Python's round() would give 48 for 48.5. The inner round removes float noise.
    return math.floor(round(100 * min(1.0, total), 6) + 0.5)


def recommend(
    profile: MatchingProfile,
    services: Sequence[Service],
    approved_categories: Iterable[str],
    concerns: Iterable[str],
    config: RankingConfig,
    reference: Reference,
    today: date,
    relaxed_distance_km: int | None = None,
) -> Result:
    approved = frozenset(approved_categories)
    if not approved:
        raise ValueError("At least one category must be approved")
    codes = frozenset(concerns)

    def outcomes(s: Service, categories: frozenset[str], km: int | None) -> set[Outcome]:
        return {c.outcome for c in run_filters(s, profile, categories, config, today, km)}

    confirmed: list[tuple[Service, Item]] = []
    unconfirmed: list[tuple[Service, Item]] = []
    for s in services:
        checks = run_filters(s, profile, approved, config, today, relaxed_distance_km)
        found = {c.outcome for c in checks}
        if Outcome.FAIL in found:
            continue
        scores = run_scoring(s, profile, approved, config, today, relaxed_distance_km)
        base = combine(scores, config.weights)
        boost = home_boost(s, codes, approved, config, reference)
        item = Item(
            service_id=s.id,
            rank=0,
            display_score=display_score(base + boost),
            base_score=base,
            boost=boost,
            distance_km=s.distance_km,
            criterion_scores={x.criterion: x.value for x in scores if x.value is not None},
            reasons=build_reasons(s, checks, scores, boost),
        )
        (unconfirmed if Outcome.UNKNOWN in found else confirmed).append((s, item))

    def ranked(group: list[tuple[Service, Item]]) -> tuple[Item, ...]:
        def key(pair: tuple[Service, Item]) -> tuple[float, float, float, int, str]:
            s, i = pair
            total = round(i.base_score + i.boost, 9)
            distance = math.inf if s.distance_km is None else s.distance_km
            checked = s.last_verified_at.toordinal() if s.last_verified_at else 0
            return (-total, -round(i.base_score, 9), distance, -checked, s.id)

        return tuple(replace(i, rank=n) for n, (_, i) in enumerate(sorted(group, key=key), start=1))

    suggested: dict[str, str] = {}
    for code in sorted(codes):
        for category in reference.concern_categories.get(code, ()):
            suggested.setdefault(category, "BOOST_HOME_CONCERN")
    for category, because in suggest(profile.model_dump(), reference.suggestion_rules):
        suggested.setdefault(category, because)
    suggested = {c: why for c, why in suggested.items() if c not in approved}

    def count(categories: frozenset[str], km: int | None) -> int:
        return sum(Outcome.FAIL not in outcomes(s, categories, km) for s in services)

    empty = not confirmed and not unconfirmed
    return Result(
        confirmed=ranked(confirmed),
        unconfirmed=ranked(unconfirmed),
        suggested_categories=tuple(suggested.items()),
        relaxation_options=relaxation_options(
            profile, approved, suggested, config, relaxed_distance_km, count
        )
        if empty
        else (),
    )
