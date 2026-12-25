"""Evaluates the small conditions used in options.json and suggestions.json.

The app has the same evaluator in app/src/domain/rules.ts. Both are checked against
contracts/fixtures/suggestions.cases.json.
"""

from typing import Any


def holds(condition: dict[str, Any], answers: dict[str, Any]) -> bool:
    if "any_of" in condition:
        return any(holds(c, answers) for c in condition["any_of"])
    value = answers.get(condition["field"])
    if "has" in condition:
        return bool(set(value or []) & set(condition["has"]))
    if "in" in condition:
        return value in condition["in"]
    if "not_subset_of" in condition:
        return not set(value or []) <= set(condition["not_subset_of"]) or not value
    raise ValueError(f"Unknown condition: {condition}")


def all_hold(conditions: list[dict[str, Any]], answers: dict[str, Any]) -> bool:
    return all(holds(c, answers) for c in conditions)


def suggest(answers: dict[str, Any], rules: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Returns (category, reason code) pairs. Each category appears once, with its first reason."""
    found: dict[str, str] = {}
    for rule in rules:
        if rule["when"] is None or not all_hold(rule["when"], answers):
            continue
        for category in rule["categories"]:
            found.setdefault(category, rule["code"])
    return list(found.items())
