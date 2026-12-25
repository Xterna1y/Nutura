"""One room check: photo quality, objects, then possible hazards. Used by the API and by try_photos."""

from dataclasses import dataclass, replace
from typing import Any

from worker.detect import Detection, Detector
from worker.quality import PhotoCheck, check_photo
from worker.rules import photo_notes, possible_concerns


@dataclass(frozen=True)
class RoomCheck:
    photos: list[PhotoCheck]
    detections: list[Detection]
    concerns: list[str]

    @property
    def usable(self) -> int:
        return sum(p.usable for p in self.photos)


def check_room(images: list[Any], room_type: str, detector: Detector) -> RoomCheck:
    checks = [check_photo(image, i) for i, image in enumerate(images)]
    kept = [c.index for c in checks if c.usable]
    found = detector.detect([images[i] for i in kept], room_type) if kept else []
    # The detector numbers photos among the ones it was given. Number them as the caregiver chose them.
    detections = [replace(d, photo=kept[d.photo]) for d in found]
    checks = [replace(c, notes=photo_notes(detections, c)) if c.usable else c for c in checks]
    return RoomCheck(checks, detections, possible_concerns(detections, room_type, checks))
