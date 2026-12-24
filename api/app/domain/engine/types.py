"""Plain data the engine works on. Nothing here touches the database."""

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Any, Literal

TriState = Literal["yes", "no", "unknown"]


class Outcome(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"
    NOT_APPLIED = "NOT_APPLIED"


@dataclass(frozen=True)
class Reason:
    code: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EligibilityRule:
    attribute: str  # age, citizenship, income, oku, diagnosis, referral
    operator: str  # in, gte, lte, unknown
    value: tuple[str, ...] = ()


@dataclass(frozen=True)
class Service:
    id: str
    categories: tuple[str, ...]
    distance_km: float | None  # None means the address is not known
    last_verified_at: date | None
    covers_area: bool = False
    home_based: bool = False
    status: str = "active"
    verification_status: str = "verified"
    step_free: TriState = "unknown"
    transport: TriState = "unknown"
    nursing_care: TriState = "unknown"
    dementia_trained: TriState = "unknown"
    secure_environment: TriState = "unknown"
    personal_care: TriState = "unknown"
    stages_served: tuple[str, ...] | None = None
    languages: tuple[str, ...] = ()  # empty means not known
    schedule: tuple[str, ...] = ()  # empty means not known
    cost_min: float | None = None
    cost_max: float | None = None
    cost_unit: str = "unknown"
    subsidy_accepted: TriState = "unknown"
    rules: tuple[EligibilityRule, ...] = ()

    @property
    def comes_to_home(self) -> bool:
        return self.home_based and self.covers_area


@dataclass(frozen=True)
class RankingConfig:
    version: int
    weights: dict[str, float]
    parameters: dict[str, Any]


@dataclass(frozen=True)
class Reference:
    """Code tables the engine needs, passed in so it stays a pure function."""

    concern_categories: dict[str, tuple[str, ...]]
    suggestion_rules: list[dict[str, Any]]


@dataclass(frozen=True)
class Check:
    criterion: str
    outcome: Outcome
    reasons: tuple[Reason, ...] = ()


@dataclass(frozen=True)
class Score:
    criterion: str
    value: float | None  # None means the criterion does not apply
    reasons: tuple[Reason, ...] = ()


@dataclass(frozen=True)
class Item:
    service_id: str
    rank: int
    display_score: int
    base_score: float
    boost: float
    distance_km: float | None
    criterion_scores: dict[str, float]
    reasons: tuple[Reason, ...]


@dataclass(frozen=True)
class RelaxationOption:
    type: Literal["DISTANCE", "CATEGORY"]
    would_find: int
    distance_limit_km: int | None = None
    category: str | None = None


@dataclass(frozen=True)
class Result:
    confirmed: tuple[Item, ...]
    unconfirmed: tuple[Item, ...]
    suggested_categories: tuple[tuple[str, str], ...]
    relaxation_options: tuple[RelaxationOption, ...]
