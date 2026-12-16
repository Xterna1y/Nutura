from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel


class OnboardingSchema(BaseModel):
    schema_version: str
    questions: list[dict[str, Any]]
    suggestions: list[dict[str, Any]]


class ProfileVersionOut(BaseModel):
    profile_version_id: str
    version_no: int


class ConsentIn(BaseModel):
    purpose: Literal["general", "home_photo"]
    notice_version: str
    granted: bool


class ConsentOut(BaseModel):
    purpose: str
    notice_version: str
    granted_at: datetime
    withdrawn_at: datetime | None


class InterpretIn(BaseModel):
    question_id: str
    transcript: str
    language: Literal["en", "ms"] = "en"


class InterpretOut(BaseModel):
    option_codes: list[str]
    confidence: float
    alternatives: list[str]
    command: Literal["REPEAT", "BACK"] | None = None
