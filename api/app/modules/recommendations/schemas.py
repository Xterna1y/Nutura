from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.core import codes
from app.modules.directory.schemas import ServiceSummary


class RecommendationIn(BaseModel):
    profile_version_id: UUID
    approved_categories: list[str] = Field(min_length=1)
    # Set only after the caregiver agrees to look further (a relaxation option).
    relaxed_distance_km: Literal[10, 20, 30] | None = None

    @field_validator("approved_categories")
    @classmethod
    def known(cls, value: list[str]) -> list[str]:
        if unknown := set(value) - set(codes.category_codes()):
            raise ValueError(f"Unknown categories: {sorted(unknown)}")
        return list(dict.fromkeys(value))


class ReasonOut(BaseModel):
    code: str
    params: dict[str, Any] = {}


class ItemOut(BaseModel):
    service_id: str
    service: ServiceSummary
    rank: int
    display_score: int
    base_score: float
    boost: float
    distance_km: float | None  # None means it comes to the home and has no known address
    reasons: list[ReasonOut]


class PlaceToCall(BaseModel):
    """On an official register but not verified, so it has no score. The caregiver calls to check it."""

    service_id: str
    service: ServiceSummary
    also_provides: list[str]  # only the types the caregiver approved
    distance_km: float
    phone: str


class SuggestedCategory(BaseModel):
    code: str
    because: str


class RelaxationOut(BaseModel):
    type: Literal["DISTANCE", "CATEGORY"]
    would_find: int
    distance_limit_km: int | None = None
    category: str | None = None


class RunOut(BaseModel):
    run_id: str
    status: Literal["current", "outdated"]
    profile_version_id: str
    approved_categories: list[str]
    config_version: int
    algorithm_version: str
    confirmed: list[ItemOut]
    unconfirmed: list[ItemOut]
    suggested_categories: list[SuggestedCategory]
    relaxation_options: list[RelaxationOut]
    # Looked up each time, not saved with the run.
    to_call: list[PlaceToCall]
