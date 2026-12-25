"""Finds objects in room photos. Owner: Reo.

The API calls this directly for the demo. In Capstone II a queue worker calls the same function.
"""

from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Protocol


@dataclass(frozen=True)
class Detection:
    label: str
    confidence: float
    box: tuple[float, float, float, float]  # x1, y1, x2, y2 as a share of the photo, 0 to 1
    photo: int = 0  # which photo it was found in, counting from 0


class Detector(Protocol):
    version: str

    def detect(self, images: list[Any], room_type: str) -> list[Detection]: ...


class StubDetector:
    """Sample output so the rest of the flow can be built without a model. It does not look at the photo."""

    version = "stub"

    def detect(self, images: list[Any], room_type: str) -> list[Detection]:
        return [Detection("toilet", 0.91, (0.3, 0.4, 0.6, 0.9))] if room_type == "BATHROOM" and images else []


class YoloDetector:
    """Pretrained COCO weights on the CPU. Downloads the weights (about 5 MB) the first time it runs."""

    version = "yolo11n-coco"

    def __init__(self) -> None:
        from ultralytics import YOLO  # optional: pip install -e "./api[vision]"

        self.model = YOLO("yolo11n.pt")

    def detect(self, images: list[Any], room_type: str) -> list[Detection]:
        found = []
        results = self.model.predict(images, device="cpu", conf=0.35, verbose=False)
        for photo, result in enumerate(results):
            for box in result.boxes:
                x1, y1, x2, y2 = (round(float(v), 4) for v in box.xyxyn[0])
                found.append(
                    Detection(
                        label=result.names[int(box.cls)],
                        confidence=round(float(box.conf), 3),
                        box=(x1, y1, x2, y2),
                        photo=photo,
                    )
                )
        return found


@lru_cache
def get_detector(backend: str) -> Detector:
    return YoloDetector() if backend == "yolo" else StubDetector()
