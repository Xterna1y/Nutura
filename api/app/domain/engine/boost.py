"""Home boost. It can only add, never subtract. Owners: Yusri, Reo."""

from collections.abc import Iterable

from app.domain.engine.types import RankingConfig, Reference, Service


def home_boost(
    s: Service, concerns: Iterable[str], approved: frozenset[str], config: RankingConfig, ref: Reference
) -> float:
    """`concerns` holds confirmed concern codes from fresh rooms only."""
    eligible = approved & set(s.categories)
    matching = {c for c in concerns if eligible & set(ref.concern_categories.get(c, ()))}
    return min(config.parameters["boost_max"], config.parameters["boost_step"] * len(matching))
