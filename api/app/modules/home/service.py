"""Module B demo slice. Runs the worker's functions directly. Owner: Reo."""

import io
from dataclasses import asdict

from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from worker.check import check_room
from worker.detect import get_detector

from app.core import codes
from app.core.config import get_settings
from app.core.db import Row, Session
from app.core.errors import AppError, FieldError
from app.modules.home.repository import home_repository
from app.modules.home.schemas import AssessmentOut, ConcernOut, PhotoOut
from app.modules.profile.repository import profile_repository
from app.modules.recommendations.repository import recommendation_repository

MAX_PHOTOS = 3
MAX_BYTES = 10 * 1024 * 1024


def _invalid(field: str, code: str, message: str) -> AppError:
    return AppError(422, "VALIDATION_FAILED", message, [FieldError(field=field, code=code)])


def _open(photo: UploadFile) -> Image.Image:
    data = photo.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise _invalid("photos", "TOO_LARGE", "Each photo must be under 10 MB")
    try:
        # Turn it the way the phone held it, then copy it as RGB, which leaves its location data behind.
        return ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise _invalid("photos", "NOT_AN_IMAGE", "That file is not a photo we can read") from exc


def assess(session: Session, room_type: str, manual: list[str], photos: list[UploadFile]) -> AssessmentOut:
    if not profile_repository(session).has_consent("home_photo"):
        raise AppError(403, "CONSENT_REQUIRED", "Home photo consent is needed first")
    if room_type not in codes.room_codes():
        raise _invalid("room_type", "UNKNOWN_OPTION", "Unknown room type")
    if any(codes.concern(c) is None for c in manual):
        raise _invalid("manual_concerns", "UNKNOWN_OPTION", "Unknown concern")
    if not photos and not manual:
        raise _invalid("photos", "REQUIRED", "Add a photo or report a concern")
    if len(photos) > MAX_PHOTOS:
        raise _invalid("photos", "TOO_MANY", f"Add up to {MAX_PHOTOS} photos")

    # Photos are checked in memory and then dropped, so none are stored, as the consent says.
    # TODO(Reo, Ki Hurn): the agreed flow uploads to a private bucket first. See docs/BACKLOG.md, B-1.
    images = [_open(p) for p in photos]
    detector = get_detector(get_settings().cv_backend)
    room = check_room(images, room_type, detector)
    if images and not room.usable and not manual:
        fields = [FieldError(field=f"photos.{p.index}", code=str(p.problem)) for p in room.photos]
        raise AppError(422, "VALIDATION_FAILED", "None of the photos is clear enough to check", fields)

    concerns: list[Row] = [
        {"concern_code": c, "source": "manual", "status": "confirmed"} for c in dict.fromkeys(manual)
    ]
    concerns += [
        {"concern_code": c, "source": "ai", "status": "potential"} for c in room.concerns if c not in manual
    ]
    home = home_repository(session)
    assessment_id, rows = home.add_assessment(
        room_type, detector.version, [asdict(d) for d in room.detections], concerns
    )
    if manual:
        home.mark_room_fresh(rows[0]["room_id"])
        recommendation_repository(session).mark_outdated()
    return AssessmentOut(
        assessment_id=assessment_id,
        room_type=room_type,
        status="partial" if room.usable < len(images) else "completed",
        model_version=detector.version,
        concerns=[ConcernOut.model_validate(r) for r in rows],
        photos=[PhotoOut(index=p.index, problem=p.problem, notes=list(p.notes)) for p in room.photos],
    )


def act_on_concern(session: Session, concern_id: str, action: str) -> ConcernOut | None:
    home = home_repository(session)
    concern = home.get_concern(concern_id)
    if concern is None:
        return None
    new_status = "confirmed" if action == "confirm" else "dismissed"
    home.set_status(concern_id, new_status)
    if action == "confirm":
        home.mark_room_fresh(concern["room_id"])
    # Dismissing a concern that was never confirmed cannot change any score.
    if "confirmed" in (concern["status"], new_status) and concern["status"] != new_status:
        recommendation_repository(session).mark_outdated()
    return ConcernOut.model_validate({**concern, "status": new_status})
