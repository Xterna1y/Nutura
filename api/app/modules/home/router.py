from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, UploadFile

from app.core.db import DataSession
from app.core.errors import not_found
from app.modules.home import service
from app.modules.home.schemas import AssessmentOut, ConcernAction, ConcernOut

router = APIRouter(tags=["home"])


@router.post("/assessments", status_code=201)
def create_assessment(
    session: DataSession,
    room_type: Annotated[str, Form()],
    manual_concerns: Annotated[list[str] | None, Form()] = None,
    photos: Annotated[list[UploadFile] | None, File()] = None,
) -> AssessmentOut:
    return service.assess(session, room_type, manual_concerns or [], photos or [])


@router.patch("/concerns/{concern_id}")
def update_concern(concern_id: UUID, body: ConcernAction, session: DataSession) -> ConcernOut:
    concern = service.act_on_concern(session, str(concern_id), body.action)
    if concern is None:
        raise not_found("Concern")
    return concern
