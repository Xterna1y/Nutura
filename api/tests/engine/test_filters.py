"""One group of tests for each mandatory criterion."""

from dataclasses import replace
from datetime import date

import pytest

from app.domain.engine.filters import months_before
from app.domain.engine.pipeline import display_score, recommend
from app.domain.engine.scoring import wc03_affordability, wc04_language
from app.domain.engine.types import EligibilityRule, Service
from app.modules.recommendations.service import reference

TODAY = date(2026, 12, 16)
OK = Service(
    id="S",
    categories=("DAY_CARE",),
    distance_km=5,
    last_verified_at=date(2026, 12, 1),
    step_free="yes",
    nursing_care="yes",
    secure_environment="yes",
    cost_max=900,
    cost_unit="per_month",
)


@pytest.fixture
def place(profile, config):
    """Returns (group, reason codes) for one service, given changes to the service and the answers."""

    def _place(service=None, relaxed=None, **answers):
        s = replace(OK, **(service or {}))
        p = profile.model_copy(update=answers)
        r = recommend(p, [s], ["DAY_CARE"], [], config, reference(), TODAY, relaxed)
        for group in ("confirmed", "unconfirmed"):
            if items := getattr(r, group):
                return group, {x.code for x in items[0].reasons}
        return "excluded", set()

    return _place


def rule(attribute, operator, *value):
    return {"rules": (EligibilityRule(attribute, operator, value),)}


def test_baseline(place):
    assert place()[0] == "confirmed"


@pytest.mark.parametrize(
    "change",
    [
        {"status": "retired"},
        {"status": "retired", "verification_status": "unverified"},
        {"verification_status": "stale"},
        {"last_verified_at": None},
        {"last_verified_at": date(2026, 6, 15)},
    ],
)
def test_mc01_must_be_listed_and_recent(place, change):
    assert place(change)[0] == "excluded"


def test_mc01_exactly_six_months_is_still_fresh(place):
    assert place({"last_verified_at": date(2026, 6, 16)})[0] == "confirmed"
    assert months_before(date(2026, 8, 31), 6) == date(2026, 2, 28)


def test_mc01_unverified_is_never_shown(place):
    group, _ = place({"verification_status": "unverified", "last_verified_at": None})
    assert group == "excluded"


def test_mc02_category_must_be_approved(place):
    assert place({"categories": ("NURSING_HOME",)})[0] == "excluded"


def test_mc03_distance(place):
    assert place({"distance_km": 10.0})[0] == "confirmed"
    assert place({"distance_km": 10.1})[0] == "excluded"
    assert place({"distance_km": 40.0}, distance_limit_km="ANY")[0] == "confirmed"
    assert place({"distance_km": 40.0, "home_based": True, "covers_area": True})[0] == "confirmed"
    group, reasons = place({"distance_km": 15.0}, relaxed=20)
    assert group == "confirmed" and "RELAXED_DISTANCE" in reasons


def test_mc03_without_an_address_only_home_visits_match(place):
    home = {"distance_km": None, "home_based": True}
    assert place({**home, "covers_area": True})[0] == "confirmed"
    assert place({**home, "covers_area": False})[0] == "excluded"
    assert place({**home, "covers_area": False}, distance_limit_km="ANY")[0] == "excluded"


@pytest.mark.parametrize("change", [{}, {"transport": "yes"}])
def test_widened_search_does_not_say_a_far_service_fits(place, change):
    # Decision 11: past the distance the caregiver chose, only RELAXED_DISTANCE is shown.
    _, reasons = place({"distance_km": 15.0, **change}, relaxed=20, can_escort="NO")
    assert "RELAXED_DISTANCE" in reasons and "MATCHED_DISTANCE" not in reasons


def test_widened_search_still_says_a_near_service_fits(place):
    _, reasons = place({"distance_km": 9.0}, relaxed=20)
    assert "MATCHED_DISTANCE" in reasons and "RELAXED_DISTANCE" not in reasons


@pytest.mark.parametrize(
    ("service", "answers", "group", "reason"),
    [
        (rule("income", "in", "RM5000_OR_LESS"), {"income_band": "RM5001_10000"}, "excluded", None),
        (rule("income", "in", "RM5000_OR_LESS"), {"income_band": "RM5000_OR_LESS"}, "confirmed", None),
        (rule("income", "in", "RM5000_OR_LESS"), {"income_band": "NOT_DISCLOSED"}, "confirmed", "ASK_INCOME"),
        (rule("oku", "in", "YES"), {"oku_status": "APPLYING"}, "unconfirmed", "UNKNOWN_ELIGIBILITY"),
        (rule("age", "gte", "60"), {"age_band": "A60_64"}, "confirmed", None),
        (rule("age", "gte", "60"), {"age_band": "U60"}, "excluded", None),
        (rule("age", "gte", "70"), {"age_band": "A65_74"}, "unconfirmed", "UNKNOWN_ELIGIBILITY"),
        (rule("citizenship", "unknown"), {}, "unconfirmed", "UNKNOWN_ELIGIBILITY"),
        (
            rule("referral", "in", "HAS_LETTER"),
            {"referral_status": "NO_LETTER"},
            "unconfirmed",
            "UNKNOWN_ELIGIBILITY",
        ),
        (rule("referral", "in", "HAS_LETTER"), {"referral_status": None}, "confirmed", "ASK_REFERRAL"),
    ],
)
def test_mc04_eligibility(place, service, answers, group, reason):
    got, reasons = place(service, **answers)
    assert got == group
    assert reason is None or reason in reasons


def test_mc05_wheelchair_access(place):
    no_step_free = {"step_free": "unknown", "transport": "no"}
    assert place(no_step_free, mobility="WHEELCHAIR") == (
        "unconfirmed",
        place(no_step_free, mobility="WHEELCHAIR")[1],
    )
    assert "UNKNOWN_ACCESS" in place(no_step_free, mobility="WHEELCHAIR")[1]
    assert place({"step_free": "no", "transport": "no"}, mobility="MOSTLY_BED")[0] == "excluded"
    assert place({"step_free": "no", "transport": "yes"}, mobility="WHEELCHAIR")[0] == "confirmed"
    assert place({"step_free": "no", "transport": "no"}, mobility="WALKS_ALONE")[0] == "confirmed"
    group, reasons = place(no_step_free, mobility="NOT_SURE")
    assert group == "confirmed" and "ASK_MOBILITY" in reasons


def test_mc06_nursing_and_secure_care(place):
    assert place({"nursing_care": "no"}, nursing_need="YES")[0] == "excluded"
    assert place({"nursing_care": "unknown"}, nursing_need="YES")[0] == "unconfirmed"
    assert place({"secure_environment": "no"}, wandering="OFTEN")[0] == "excluded"
    assert place({"secure_environment": "no"}, wandering="SOMETIMES")[0] == "confirmed"
    group, reasons = place({"nursing_care": "no"}, nursing_need="NOT_SURE")
    assert group == "confirmed" and "ASK_NURSING" in reasons


@pytest.mark.parametrize(
    ("category", "group"),
    [
        ("HOME_CARE", "excluded"),
        ("DAY_CARE", "excluded"),
        ("RESPITE", "excluded"),
        ("NURSING_HOME", "excluded"),
        ("MEMORY_CLINIC", "confirmed"),
        ("REHAB", "confirmed"),
        ("NGO_SUPPORT", "confirmed"),
        ("PATIENT_TRANSPORT", "confirmed"),
        ("EQUIPMENT_HOME_MOD", "confirmed"),
    ],
)
def test_mc06_nursing_applies_only_to_hands_on_care(profile, config, category, group):
    s = replace(OK, categories=(category,), nursing_care="no")
    p = profile.model_copy(update={"nursing_need": "YES"})
    r = recommend(p, [s], [category], [], config, reference(), TODAY)
    assert ("confirmed" if r.confirmed else "excluded") == group


def test_mc07_free_only(place):
    assert place({"subsidy_accepted": "no"}, budget_band="FREE_ONLY")[0] == "excluded"
    group, reasons = place(budget_band="FREE_ONLY")  # nobody asked about a subsidy
    assert group == "unconfirmed" and "UNKNOWN_SUBSIDY" in reasons
    assert "UNKNOWN_SUBSIDY" not in place()[1]
    assert place({"cost_unit": "free", "cost_max": None}, budget_band="FREE_ONLY")[0] == "confirmed"
    assert place({"subsidy_accepted": "yes"}, budget_band="FREE_ONLY")[0] == "confirmed"
    assert place({"cost_unit": "unknown", "cost_max": None}, budget_band="FREE_ONLY")[0] == "unconfirmed"


def test_only_a_confirmed_subsidy_adds_to_the_score(profile):
    low = profile.model_copy(update={"income_band": "RM5000_OR_LESS", "budget_band": "U500"})
    score = {
        x: wc03_affordability(replace(OK, subsidy_accepted=x), low).value for x in ("yes", "no", "unknown")
    }
    assert score == {"yes": 0.5, "no": 0.4, "unknown": 0.4}


def test_shared_languages_are_in_one_order(profile):
    chosen = profile.model_copy(update={"languages": ["TAMIL", "ENGLISH", "MALAY"]})
    found = wc04_language(replace(OK, languages=("MALAY", "TAMIL", "ENGLISH")), chosen).reasons[0]
    assert found.params == {"languages": ["ENGLISH", "MALAY", "TAMIL"]}


def test_stage_never_filters(place):
    assert place({"stages_served": ("EARLY",)}, stage="LATE")[0] == "confirmed"


def test_no_results_offers_the_first_distance_that_helps(profile, config):
    far = replace(OK, distance_km=25)
    r = recommend(profile, [far], ["DAY_CARE"], [], config, reference(), TODAY)
    assert not r.confirmed and not r.unconfirmed
    assert [(o.type, o.distance_limit_km, o.would_find) for o in r.relaxation_options] == [
        ("DISTANCE", 30, 1)
    ]


def test_relaxing_never_offers_a_service_that_fails_another_rule(profile, config):
    far = replace(OK, distance_km=15, **rule("income", "in", "RM5000_OR_LESS"))
    assert recommend(profile, [far], ["DAY_CARE"], [], config, reference(), TODAY).relaxation_options == ()


def test_display_score_rounds_half_up():
    assert [display_score(x) for x in (0.485, 0.8635, 1.2)] == [49, 86, 100]
