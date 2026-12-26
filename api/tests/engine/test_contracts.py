"""The code files must agree with each other and with the engine."""

import json
import re

from app.core import codes
from app.core.config import API_DIR, REPO_ROOT
from app.domain.rules import suggest


def test_suggestion_cases():
    for case in json.loads((REPO_ROOT / "contracts/fixtures/suggestions.cases.json").read_text()):
        got = [c for c, _ in suggest(case["answers"], codes.load("suggestions"))]
        assert got == case["expected"], case["name"]


def test_every_reason_the_engine_uses_has_text():
    source = "".join(p.read_text() for p in (API_DIR / "app/domain/engine").glob("*.py"))
    used = set(re.findall(r'"((?:MATCHED|UNMET|UNKNOWN|ASK|RELAXED|VERIFIED|BOOST)_[A-Z_]+[A-Z])"', source))
    attributes = ["AGE", "CITIZENSHIP", "INCOME", "OKU", "DIAGNOSIS", "REFERRAL"]
    used |= {f"ASK_{a}" for a in attributes}
    assert len(used) > 25
    assert used <= {r["code"] for r in codes.load("reasons")}


def test_categories_are_known_everywhere():
    known = set(codes.category_codes())
    for source in ("concerns", "suggestions"):
        for row in codes.load(source):
            assert set(row["categories"]) <= known


def test_everything_shown_has_both_languages():
    def walk(node):
        if isinstance(node, dict):
            if "en" in node:
                assert node["en"] and node.get("ms"), node
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    for path in codes.CODES_DIR.glob("*.json"):
        walk(json.loads(path.read_text(encoding="utf-8")))


def test_weights_add_up_to_one():
    assert abs(sum(codes.load("ranking_config")["weights"].values()) - 1) < 1e-9
