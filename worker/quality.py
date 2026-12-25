"""Checks that a room photo is clear enough to look at. Owner: Reo.

The handover put this check in the app. It runs here instead, because Expo Go cannot read a photo's
pixels without extra native code, and one check here works for every phone and for the web.
The limits were set on a few test photos only. Change them after trying real phone photos
(python -m worker.try_photos).
"""

from dataclasses import dataclass, field

from PIL import Image, ImageFilter, ImageStat

MIN_SIDE = 240  # pixels on the short side. Smaller photos are too small to find objects in.
TOO_DARK = 40  # average brightness out of 255
DIM = 75  # below this, the room may be poorly lit
TOO_BRIGHT = 235
# Sharpness is the Laplacian variance at 640 pixels wide. Plain tiled walls score low even when sharp,
# so only clearly blurred photos are left out, and slightly soft ones get a note.
BLURRY = 60
SOFT = 120

LAPLACIAN = ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], scale=1, offset=128)


@dataclass(frozen=True)
class PhotoCheck:
    index: int
    brightness: float
    sharpness: float
    # Why the photo was left out, or None if it is used.
    problem: str | None = None
    # Things to tell the caregiver about a photo that is still used.
    notes: tuple[str, ...] = field(default=())

    @property
    def usable(self) -> bool:
        return self.problem is None

    @property
    def dim(self) -> bool:
        return self.usable and self.brightness < DIM


def check_photo(image: Image.Image, index: int = 0) -> PhotoCheck:
    if min(image.size) < MIN_SIDE:
        return PhotoCheck(index, 0.0, 0.0, "TOO_SMALL")
    grey = image.convert("L")
    grey.thumbnail((640, 640))
    brightness = ImageStat.Stat(grey).mean[0]
    sharpness = ImageStat.Stat(grey.filter(LAPLACIAN)).var[0]
    problem = None
    if brightness < TOO_DARK:
        problem = "TOO_DARK"
    elif brightness > TOO_BRIGHT:
        problem = "TOO_BRIGHT"
    elif sharpness < BLURRY:
        problem = "BLURRY"
    notes = ("SOFT",) if problem is None and sharpness < SOFT else ()
    return PhotoCheck(index, round(brightness, 1), round(sharpness, 1), problem, notes)
