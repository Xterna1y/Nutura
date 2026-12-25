"""Photo quality, hazard rules and the room check (Module B)."""

import random

from PIL import Image, ImageFilter
from worker.check import check_room
from worker.detect import Detection, StubDetector
from worker.quality import check_photo
from worker.rules import FLOOR_ITEMS, possible_concerns

from app.core import codes


def textured(size=(400, 300), brightness=1.0) -> Image.Image:
    """The same detailed grey picture every time, so the scores do not change between runs."""
    rng = random.Random(7)
    pixels = bytes(rng.randrange(256) for _ in range(size[0] * size[1]))
    return Image.frombytes("L", size, pixels).point(lambda v: v * brightness).convert("RGB")


def found(label, bottom=0.5, photo=0):
    return Detection(label, 0.8, (0.2, bottom - 0.2, 0.4, bottom), photo)


def test_a_clear_photo_is_used():
    check = check_photo(textured())
    assert (check.usable, check.dim, check.notes) == (True, False, ())


def test_photos_that_cannot_be_checked():
    assert check_photo(textured().filter(ImageFilter.GaussianBlur(6))).problem == "BLURRY"
    assert check_photo(textured(brightness=0.2)).problem == "TOO_DARK"
    assert check_photo(Image.new("RGB", (400, 300), (250, 250, 250))).problem == "TOO_BRIGHT"
    assert check_photo(textured((200, 150))).problem == "TOO_SMALL"


def test_a_dim_photo_is_used_and_hints_at_low_light():
    dim = check_photo(textured(brightness=0.5))
    assert dim.usable and dim.dim
    assert possible_concerns([], "LIVING_ROOM", [dim]) == ["LOW_LIGHT"]


def test_a_slightly_soft_photo_is_used_with_a_note():
    soft = check_photo(textured().filter(ImageFilter.GaussianBlur(1.4)))
    assert soft.usable and soft.notes == ("SOFT",), soft


def test_rules():
    assert possible_concerns([found("toilet")], "BATHROOM") == ["NO_GRAB_BAR"]
    assert possible_concerns([found("backpack", bottom=0.9)], "BEDROOM") == ["TRIP_CLUTTER"]
    assert possible_concerns([found("backpack", bottom=0.5)], "BEDROOM") == []  # on a chair or a hook
    assert possible_concerns([found("knife")], "KITCHEN") == ["ITEMS_IN_REACH"]
    assert possible_concerns([found("person"), found("bed")], "BEDROOM") == []


def test_every_hazard_the_rules_give_is_in_the_contract():
    everything = [found(x, bottom=0.9) for x in ["toilet", "knife", *FLOOR_ITEMS]]
    dim = check_photo(textured(brightness=0.5))
    given = possible_concerns(everything, "KITCHEN", [dim])
    assert set(given) <= {c["code"] for c in codes.load("concerns")}
    assert len(given) == 4


class Recorder:
    """Finds a toilet and a person in the first photo it is given."""

    version = "test"

    def detect(self, images, room_type):
        self.given = len(images)
        return [found("toilet"), found("person")]


def test_room_check_skips_bad_photos_and_numbers_the_rest_as_sent():
    detector = Recorder()
    room = check_room([textured(brightness=0.1), textured()], "BATHROOM", detector)
    assert detector.given == 1
    assert [p.problem for p in room.photos] == ["TOO_DARK", None]
    assert {d.photo for d in room.detections} == {1}
    assert room.photos[1].notes == ("PERSON",)
    assert room.concerns == ["NO_GRAB_BAR"]


def test_nothing_is_detected_when_no_photo_is_usable():
    room = check_room([textured(brightness=0.1)], "BATHROOM", StubDetector())
    assert (room.usable, room.detections, room.concerns) == (0, [], [])
