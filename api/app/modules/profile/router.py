from fastapi import APIRouter

from app.core import codes
from app.core.auth import CurrentUser
from app.core.db import DataSession
from app.core.errors import AppError, FieldError, not_found
from app.domain.mapper.interpret import interpret
from app.domain.profile import MatchingProfile
from app.modules.directory.repository import directory_repository
from app.modules.profile import service
from app.modules.profile.repository import profile_repository
from app.modules.profile.schemas import (
    ConsentIn,
    ConsentOut,
    InterpretIn,
    InterpretOut,
    OnboardingSchema,
    ProfileVersionOut,
)
from app.modules.recommendations.repository import recommendation_repository

router = APIRouter(tags=["profile"])


@router.get("/onboarding/schema")
def onboarding_schema() -> OnboardingSchema:
    return OnboardingSchema(**codes.load("options"), suggestions=codes.load("suggestions"))


@router.post("/consents", status_code=201)
def set_consent(body: ConsentIn, session: DataSession) -> ConsentOut:
    row = profile_repository(session).set_consent(body.purpose, body.notice_version, body.granted)
    if row is None:
        raise not_found("Consent")
    return ConsentOut.model_validate(row)


@router.post("/voice/interpret")
def voice_interpret(body: InterpretIn, _: CurrentUser) -> InterpretOut:
    question = codes.question(body.question_id)
    if question is None or not question["voice"]:
        field = FieldError(field="question_id", code="NOT_A_VOICE_QUESTION")
        raise AppError(422, "VALIDATION_FAILED", "This question cannot be answered by voice", [field])
    # The transcript is used here and dropped. Never log or store it (handover section 7).
    return InterpretOut(**interpret(question, body.transcript))


@router.post("/profile/versions", status_code=201)
def save_profile(body: MatchingProfile, session: DataSession) -> ProfileVersionOut:
    profiles = profile_repository(session)
    if not profiles.has_consent("general"):
        raise AppError(403, "CONSENT_REQUIRED", "General consent is needed first")
    row = profiles.add_version(service.validate(body, directory_repository(session)))
    recommendation_repository(session).mark_outdated()
    return ProfileVersionOut(profile_version_id=row["id"], version_no=row["version_no"])
