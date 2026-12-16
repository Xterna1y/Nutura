"""Loads contracts/codes. Codes are defined there once and never repeated in Python."""

import json
from functools import lru_cache
from typing import Any

from app.core.config import REPO_ROOT

CODES_DIR = REPO_ROOT / "contracts" / "codes"


@lru_cache
def load(name: str) -> Any:
    return json.loads((CODES_DIR / f"{name}.json").read_text(encoding="utf-8"))


def category_codes() -> list[str]:
    return [c["code"] for c in load("categories")]


def questions() -> list[dict[str, Any]]:
    return load("options")["questions"]


def question(question_id: str) -> dict[str, Any] | None:
    return next((q for q in questions() if q["id"] == question_id), None)


def concern(code: str) -> dict[str, Any] | None:
    return next((c for c in load("concerns") if c["code"] == code), None)


def room_codes() -> list[str]:
    return [r["code"] for r in load("rooms")]
