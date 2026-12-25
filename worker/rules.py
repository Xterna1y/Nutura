"""Turns detected objects and photo checks into possible hazard codes. Owner: Reo.

Every result is only "possible": the caregiver confirms or dismisses it. The detector knows the 80
everyday COCO objects only, so most hazards (grab bars, wet floors, exit doors, handrails) cannot be
seen and are reported by hand instead.
"""

from worker.detect import Detection
from worker.quality import PhotoCheck

# Loose things that trip people when they lie on the floor.
FLOOR_ITEMS = {"backpack", "handbag", "suitcase", "sports ball", "skateboard", "umbrella", "teddy bear"}
# A box ending this far down the photo is taken to be on the floor.
FLOOR_LINE = 0.75
SHARP_ITEMS = {"knife", "scissors"}


def possible_concerns(
    detections: list[Detection], room_type: str, checks: list[PhotoCheck] | None = None
) -> list[str]:
    labels = {d.label for d in detections}
    found: list[str] = []
    # COCO has no grab bar, so "no grab bar seen" is true for every toilet. That is why this stays
    # "possible" until the caregiver confirms it. A real check needs a model trained on grab bars.
    if "toilet" in labels and "grab_bar" not in labels:
        found.append("NO_GRAB_BAR")
    if any(d.label in FLOOR_ITEMS and d.box[3] >= FLOOR_LINE for d in detections):
        found.append("TRIP_CLUTTER")
    if labels & SHARP_ITEMS:
        found.append("ITEMS_IN_REACH")
    # Phones brighten dark rooms by themselves, so a dim photo is only a hint about the lighting.
    if any(c.dim for c in checks or []):
        found.append("LOW_LIGHT")
    return found


def photo_notes(detections: list[Detection], check: PhotoCheck) -> tuple[str, ...]:
    """Notes for one photo that is still used."""
    people = any(d.label == "person" and d.photo == check.index for d in detections)
    return (*check.notes, *(("PERSON",) if people else ()))
