"""Turns detected objects into possible concern codes. Owner: Reo."""

from worker.detect import Detection


def possible_concerns(detections: list[Detection], room_type: str) -> list[str]:
    labels = {d.label for d in detections}
    concerns = []
    # COCO has no grab bar class, so "no grab bar detected" is always true with the demo model and
    # this fires for every toilet. That is why the result is only ever "possible" and the caregiver
    # confirms it. A real check needs a model trained on grab bars.
    if "toilet" in labels and "grab_bar" not in labels:
        concerns.append("NO_GRAB_BAR")
    # TODO(Reo): stairs and handrails are not in COCO either. Use a manual report for those.
    return concerns
