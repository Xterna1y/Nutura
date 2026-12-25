from typing import Literal

from pydantic import BaseModel


class ConcernOut(BaseModel):
    id: str
    room_type: str
    concern_code: str
    source: Literal["ai", "manual"]
    status: Literal["potential", "confirmed", "dismissed", "resolved", "expired"]


class PhotoOut(BaseModel):
    index: int
    # TOO_SMALL, TOO_DARK, TOO_BRIGHT or BLURRY when the photo was left out, otherwise null.
    problem: str | None
    # SOFT (a little blurry) or PERSON (shows someone) for a photo that was still used.
    notes: list[str] = []


class AssessmentOut(BaseModel):
    assessment_id: str
    room_type: str
    status: Literal["queued", "processing", "completed", "partial", "failed"]
    # "stub" means sample detections, not a real photo check. The app must say so.
    model_version: str
    concerns: list[ConcernOut]
    # One entry for each photo sent, in the order sent. "partial" means some were left out.
    photos: list[PhotoOut] = []


class ConcernAction(BaseModel):
    action: Literal["confirm", "dismiss"]
