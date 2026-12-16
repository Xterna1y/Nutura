"""The matching profile from handover section 5.1."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class Area(BaseModel):
    postcode: str


class MatchingProfile(BaseModel):
    """Answer codes are checked against contracts/codes/options.json in modules/profile/service.py.

    A field is left out only when its question was not shown or was optional.
    "Not sure" is NOT_SURE and "prefer not to say" is NOT_DISCLOSED, never null.
    """

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    area: Area
    distance_limit_km: int | Literal["ANY"]
    can_escort: str | None = None
    caregiver_break: str | None = None
    categories_sought: list[str]
    budget_band: str
    schedule_slots: list[str] = []
    age_band: str
    mobility: str
    recent_fall: str
    wandering: str
    supervision_need: str
    personal_care: str
    nursing_need: str
    languages: list[str]
    diagnosis_status: str
    referral_status: str | None = None
    stage: str | None = None
    citizenship: str
    oku_status: str
    income_band: str
    input_modes: dict[str, Literal["VOICE", "TAP"]] = {}
