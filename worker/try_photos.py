"""Runs the photo check on your own photos and prints what it finds. Nothing is saved or sent.

From the repo folder, after  pip install -e "./api[vision]":
    python -m worker.try_photos BATHROOM photos/bath1.jpg photos/bath2.jpg
    python -m worker.try_photos KITCHEN photos/*.jpg --backend stub
"""

import argparse
from pathlib import Path

from PIL import Image, ImageOps

from worker.check import check_room
from worker.detect import get_detector


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("room", help="BATHROOM, BEDROOM, LIVING_ROOM, KITCHEN, STAIRS or OTHER")
    parser.add_argument("photos", nargs="+", type=Path)
    parser.add_argument("--backend", choices=["yolo", "stub"], default="yolo")
    args = parser.parse_args()

    images = [ImageOps.exif_transpose(Image.open(p)).convert("RGB") for p in args.photos]
    result = check_room(images, args.room, get_detector(args.backend))

    for path, c in zip(args.photos, result.photos, strict=True):
        state = c.problem or "used"
        notes = ", ".join(c.notes)
        print(f"\n{path.name}: {state}  brightness {c.brightness}  sharpness {c.sharpness}  {notes}")
        for d in sorted((d for d in result.detections if d.photo == c.index), key=lambda d: -d.confidence):
            box = ", ".join(f"{v:.2f}" for v in d.box)
            print(f"    {d.label:14} {d.confidence:.2f}   box {box}")
    print("\nPossible concerns:", ", ".join(result.concerns) or "none")


if __name__ == "__main__":
    main()
