from datetime import date, timedelta

import pytest
from recheck.status import ACTIVE, LIKELY_ACTIVE, LIKELY_CLOSED, UNSURE, Evidence, decide

TODAY = date(2026, 12, 24)


def ago(days: int) -> date:
    return TODAY - timedelta(days=days)


@pytest.mark.parametrize(
    ("fails", "sign", "expected"),
    [
        ([], 0, ACTIVE),
        ([], 92, ACTIVE),
        ([], 93, LIKELY_ACTIVE),
        ([], 366, UNSURE),
        ([], None, UNSURE),
        ([0], 40, ACTIVE),  # one failure changes nothing
        ([0, 0, 0], 40, ACTIVE),  # three tries on one day are one failure
        ([7, 0], 40, UNSURE),
        ([13, 7, 0], 40, UNSURE),  # three failures, but too close together
        ([14, 7, 0], 40, LIKELY_CLOSED),
        ([14, 7, 0], 3, ACTIVE),  # posted after the site went down
    ],
)
def test_failures_and_signs(fails, sign, expected):
    history = [(ago(30), "ok"), *((ago(d), "failed") for d in fails)]
    assert decide(Evidence(history, None if sign is None else ago(sign)), TODAY)[0] == expected


def test_blocked_checks_are_not_failures_and_a_good_check_resets():
    blocked = [(ago(d), "not_checked") for d in (21, 14, 7, 0)]
    assert decide(Evidence(blocked, ago(40)), TODAY)[0] == ACTIVE
    recovered = [(ago(21), "failed"), (ago(14), "failed"), (ago(7), "ok"), (ago(0), "failed")]
    assert decide(Evidence(recovered, ago(40)), TODAY)[0] == ACTIVE


def test_page_wording():
    ok = [(TODAY, "ok")]
    assert decide(Evidence(ok, TODAY, closed="permanently closed"), TODAY)[0] == LIKELY_CLOSED
    assert decide(Evidence(ok, TODAY, paused="temporarily closed"), TODAY)[0] == UNSURE
    assert decide(Evidence(ok, TODAY, identity_lost=True), TODAY)[0] == UNSURE
