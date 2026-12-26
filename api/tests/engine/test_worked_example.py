"""The worked example from handover section 8.

The handover gives the results but not every input. The values marked "assumed" are the ones that
reproduce its scores. Check them against the report.
"""

from dataclasses import replace
from datetime import date

import pytest

from app.domain.engine.pipeline import recommend
from app.domain.engine.types import EligibilityRule, Service
from app.modules.recommendations.service import reference

TODAY = date(2026, 12, 16)
RECENT = date(2026, 12, 1)
base = Service(
    id="",
    categories=(),
    distance_km=0,
    last_verified_at=RECENT,
    languages=("MANDARIN",),
    schedule=("WEEKDAY_DAY",),
)

A = replace(
    base,
    id="A",
    categories=("DAY_CARE", "RESPITE"),
    distance_km=4.2,
    cost_max=900,
    cost_unit="per_month",
    dementia_trained="yes",  # assumed, with the next two
    personal_care="yes",
    secure_environment="yes",
)
B = replace(
    base,
    id="B",
    categories=("DAY_CARE",),
    distance_km=7.8,
    cost_max=60,
    cost_unit="per_day",
    dementia_trained="yes",  # assumed. Personal care and secure environment unknown.
)
C = replace(A, id="C", rules=(EligibilityRule("income", "in", ("RM5000_OR_LESS",)),))
D = replace(
    base,
    id="D",
    categories=("REHAB",),
    distance_km=6.0,
    cost_max=120,
    cost_unit="per_session",
    rules=(EligibilityRule("referral", "in", ("HAS_LETTER",)),),
)
# The handover gives only E's category, undecided citizenship rule and score. The rest is assumed.
E = replace(
    base,
    id="E",
    categories=("DAY_CARE",),
    distance_km=8.5,
    languages=(),
    last_verified_at=date(2026, 9, 20),
    rules=(EligibilityRule("citizenship", "unknown"),),
)
F = replace(A, id="F", categories=("NURSING_HOME",))
APPROVED = ["DAY_CARE", "RESPITE", "REHAB"]


def run(profile, config, concerns=("TRIP_RUG",)):
    return recommend(profile, [F, E, D, C, B, A], APPROVED, concerns, config, reference(), TODAY)


def test_worked_example(profile, config):
    result = run(profile, config)
    got = [(i.service_id, i.rank, i.display_score) for i in result.confirmed]
    assert got == [("A", 1, 86), ("D", 2, 66), ("B", 3, 61)]
    scores = {i.service_id: i for i in result.confirmed}
    assert scores["A"].base_score == pytest.approx(0.864, abs=0.001)
    assert scores["D"].base_score == pytest.approx(0.578, abs=0.001)
    assert scores["D"].boost == pytest.approx(0.08)
    assert scores["B"].base_score == pytest.approx(0.609, abs=0.001)
    assert [(i.service_id, i.display_score) for i in result.unconfirmed] == [("E", 49)]


def test_boost_only_adds(profile, config):
    before = {i.service_id: i for i in run(profile, config, concerns=()).confirmed}
    after = {i.service_id: i for i in run(profile, config).confirmed}
    assert before.keys() == after.keys()
    for key, item in after.items():
        assert item.base_score == before[key].base_score
        assert item.display_score >= before[key].display_score
    assert after["D"].reasons[0].code == "BOOST_HOME_CONCERN"
    assert after["D"].reasons[0].params == {"points": 8}


def test_boost_is_capped(profile, config):
    result = run(profile, config, ["TRIP_RUG", "TRIP_CLUTTER", "NO_GRAB_BAR", "TRIP_RUG"])
    assert {i.service_id: i.boost for i in result.confirmed}["D"] == pytest.approx(0.16)


def test_concern_suggests_a_category_that_is_not_approved(profile, config):
    assert ("EQUIPMENT_HOME_MOD", "BOOST_HOME_CONCERN") in run(profile, config).suggested_categories
