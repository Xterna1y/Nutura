from datetime import date
from typing import Literal

from pydantic import BaseModel

TriState = Literal["yes", "no", "unknown"]


class ServiceSummary(BaseModel):
    """What a result card needs."""

    id: str
    name_en: str
    name_ms: str
    category_code: str
    last_verified_at: date | None  # None means not verified yet
    is_demo: bool


class Rule(BaseModel):
    attribute: str
    operator: str
    value: list[str] = []


class ServicePhoto(BaseModel):
    """Stays on the provider's own website. The app must show which site it is from."""

    url: str
    page_url: str
    shows: Literal["outside", "inside", "room", "living", "dining", "garden", "therapy", "vehicle"]


class ServiceDetail(ServiceSummary):
    also_provides: list[str]
    description_en: str
    provider_name: str
    phone: str | None
    whatsapp: str | None
    website: str | None
    area_name: str
    address: str | None  # None means we do not know it
    photos: list[ServicePhoto]
    home_based: bool
    step_free: TriState
    transport: TriState
    nursing_care: TriState
    dementia_trained: TriState
    secure_environment: TriState
    personal_care: TriState
    stages_served: list[str] | None
    languages: list[str]
    schedule: list[str]
    cost_min: float | None
    cost_max: float | None
    cost_unit: str
    subsidy_accepted: TriState
    rules: list[Rule]
    source_type: str
    source_url: str | None
    # Names of the fields above that nobody has confirmed, for "Please check with the provider".
    unknown_fields: list[str]
