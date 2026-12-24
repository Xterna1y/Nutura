"""Decides how sure we are that a place is still running. Pure functions, no clock and no network."""

from dataclasses import dataclass
from datetime import date

ACTIVE = "Active"
LIKELY_ACTIVE = "Likely active"
UNSURE = "Unsure"
LIKELY_CLOSED = "Likely closed"

FRESH_DAYS = 92  # about three months
OLD_DAYS = 365  # past this, a dated sign says nothing about today
FAILS_UNSURE = 2
FAILS_CLOSED = 3
CLOSED_SPAN_DAYS = 14


@dataclass(frozen=True)
class Evidence:
    """history holds (day, outcome) oldest first, where outcome is ok, failed or not_checked."""

    history: list[tuple[date, str]]
    last_sign: date | None = None
    closed: str | None = None
    paused: str | None = None
    identity_lost: bool = False


def failing_days(history: list[tuple[date, str]]) -> list[date]:
    """The days in the current unbroken run of failures. Two failures on one day count once."""
    days: list[date] = []
    for day, outcome in reversed(history):
        if outcome == "ok":
            break
        if outcome == "failed" and day not in days:
            days.append(day)
    return days[::-1]


def decide(e: Evidence, today: date) -> tuple[str, str]:
    if e.closed:
        return LIKELY_CLOSED, f'the page says "{e.closed}"'
    fails = failing_days(e.history)
    if e.last_sign and fails and e.last_sign >= fails[0]:
        fails = []  # it showed life after the site went down
    if len(fails) >= FAILS_CLOSED and (fails[-1] - fails[0]).days >= CLOSED_SPAN_DAYS:
        return LIKELY_CLOSED, f"{len(fails)} failed checks since {fails[0]} and no other sign of life"
    if len(fails) >= FAILS_UNSURE:
        return UNSURE, f"{len(fails)} failed checks since {fails[0]}"
    if e.paused:
        return UNSURE, f'the page says "{e.paused}"'
    if e.identity_lost:
        return UNSURE, "the page loads but no longer shows its name or number"
    if not e.last_sign:
        return UNSURE, "no dated sign of activity"
    age = (today - e.last_sign).days
    if age > OLD_DAYS:
        return UNSURE, f"the last dated sign is {e.last_sign}, over a year ago"
    if age > FRESH_DAYS:
        return LIKELY_ACTIVE, f"last dated sign {e.last_sign}, site still up"
    return ACTIVE, f"dated sign {e.last_sign}"
