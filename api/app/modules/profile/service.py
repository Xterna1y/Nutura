"""Checks a profile against the question set in contracts/codes/options.json."""

from typing import Any

from app.core import codes
from app.core.errors import AppError, FieldError
from app.domain.profile import MatchingProfile
from app.domain.rules import all_hold
from app.modules.directory.repository import DirectoryRepository


def validate(profile: MatchingProfile, directory: DirectoryRepository) -> dict[str, Any]:
    """Returns the profile to store. Raises VALIDATION_FAILED listing every field that is wrong."""
    data = profile.model_dump(exclude_none=True)
    errors: list[FieldError] = []

    if directory.area_of(profile.area.postcode) is None:
        errors.append(FieldError(field="postcode", code="POSTCODE_NOT_IN_AREA"))

    for q in codes.questions():
        field = q["field"]
        if q["type"] == "postcode":
            continue
        if not all_hold(q.get("visible_when", []), data):
            # The question was not shown, so any leftover answer is dropped rather than scored.
            data.pop(field, None)
            continue
        value = data.get(field)
        if value is None or (value == [] and field != "categories_sought"):
            # categories_sought is empty when the caregiver chose "Suggest for me".
            if q["required"]:
                errors.append(FieldError(field=field, code="REQUIRED"))
            continue
        allowed = {o.get("value", o["code"]) for o in q["options"]} - {"SUGGEST"}
        if not set(value if isinstance(value, list) else [value]) <= allowed:
            errors.append(FieldError(field=field, code="UNKNOWN_OPTION"))

    if errors:
        raise AppError(422, "VALIDATION_FAILED", "Some answers need another look", errors)
    return data
