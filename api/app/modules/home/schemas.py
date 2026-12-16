from typing import Literal

from pydantic import BaseModel


class ConcernOut(BaseModel):
    id: str
    room_type: str
    concern_code: str
    source: Literal["ai", "manual"]
    status: Literal["potential", "confirmed", "dismissed", "resolved", "expired"]


class AssessmentOut(BaseModel):
    assessment_id: str
    room_type: str
    status: Literal["queued", "processing", "completed", "partial", "failed"]
    # "stub" means sample detections, not a real photo check. The app must say so.
    model_version: str
    concerns: list[ConcernOut]


class ConcernAction(BaseModel):
    action: Literal["confirm", "dismiss"]
