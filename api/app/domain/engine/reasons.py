"""Orders the reasons shown in "Why this suggestion". The text lives in contracts/codes/reasons.json."""

from app.domain.engine.types import Check, Reason, Score, Service

MAX_MATCHED = 3
MATCHED_ORDER = [
    "MATCHED_CATEGORY",
    "MATCHED_HOME_BASED",
    "MATCHED_DISTANCE",
    "MATCHED_FREE",
    "MATCHED_BUDGET",
    "MATCHED_LANGUAGE",
    "MATCHED_DEMENTIA_CARE",
    "MATCHED_SCHEDULE",
]


def build_reasons(s: Service, checks: list[Check], scores: list[Score], boost: float) -> tuple[Reason, ...]:
    """Order: home boost, up to 3 matched, all unmet, unknown, ask, then notes."""
    parts: list[Check | Score] = [*checks, *scores]
    found = [r for part in parts for r in part.reasons]

    def starting(prefix: str) -> list[Reason]:
        return [r for r in found if r.code.startswith(prefix)]

    matched = sorted(starting("MATCHED_"), key=lambda r: MATCHED_ORDER.index(r.code))[:MAX_MATCHED]
    home = [Reason("HOME_CONCERN", {"points": round(boost * 100)})] if boost else []
    verified = s.last_verified_at
    return (
        *home,
        *matched,
        *starting("UNMET_"),
        *starting("UNKNOWN_"),
        *starting("ASK_"),
        *starting("RELAXED_"),
        *([Reason("VERIFIED_ON", {"date": verified.isoformat()})] if verified else []),
    )
