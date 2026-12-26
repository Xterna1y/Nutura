"""Mandatory criteria MC-01 to MC-07. Owner: Yusri.

Each returns PASS, FAIL, UNKNOWN or NOT_APPLIED:
  FAIL         the service is never shown
  UNKNOWN      the service goes to "To check"
  NOT_APPLIED  the caregiver did not say, so nothing is excluded and an ASK_ reason is added
"""

import calendar
from datetime import date

from app.domain.engine.types import Check, EligibilityRule, Outcome, RankingConfig, Reason, Service
from app.domain.profile import MatchingProfile

NOT_STATED = {None, "NOT_SURE", "NOT_DISCLOSED"}
AGE_RANGES = {"U60": (0, 59), "A60_64": (60, 64), "A65_74": (65, 74), "A75_PLUS": (75, 200)}
# Something they can still get, so a rule asking for it is undecided rather than failed.
PENDING = {"APPLYING", "AWAITING", "NO_LETTER"}


def months_before(today: date, months: int) -> date:
    year, month0 = divmod(today.year * 12 + today.month - 1 - months, 12)
    return date(year, month0 + 1, min(today.day, calendar.monthrange(year, month0 + 1)[1]))


def any_of(*values: str) -> Outcome:
    """Three-valued OR over yes / no / unknown."""
    if "yes" in values:
        return Outcome.PASS
    return Outcome.UNKNOWN if "unknown" in values else Outcome.FAIL


def distance_limit(profile: MatchingProfile, relaxed_km: int | None) -> float | None:
    """None means no limit."""
    if profile.distance_limit_km == "ANY":
        return None
    return max(profile.distance_limit_km, relaxed_km or 0)


def mc01_listed(s: Service, config: RankingConfig, today: date) -> Check:
    ok = (
        s.status == "active"
        and s.verification_status == "verified"
        and s.last_verified_at is not None
        and s.last_verified_at >= months_before(today, config.parameters["stale_months"])
    )
    return Check("MC-01", Outcome.PASS if ok else Outcome.FAIL)


def mc02_category(s: Service, approved: frozenset[str]) -> Check:
    return Check("MC-02", Outcome.PASS if approved & set(s.categories) else Outcome.FAIL)


def mc03_distance(s: Service, p: MatchingProfile, relaxed_km: int | None) -> Check:
    if s.comes_to_home:
        return Check("MC-03", Outcome.PASS)
    if s.distance_km is None:
        return Check("MC-03", Outcome.FAIL)
    limit = distance_limit(p, relaxed_km)
    if limit is None or s.distance_km <= limit:
        chosen = p.distance_limit_km
        further = chosen != "ANY" and s.distance_km > chosen
        return Check("MC-03", Outcome.PASS, (Reason("RELAXED_DISTANCE", {"km": chosen}),) if further else ())
    return Check("MC-03", Outcome.FAIL)


def _rule_outcome(rule: EligibilityRule, answer: str) -> Outcome:
    if rule.operator in ("gte", "lte"):
        low, high = AGE_RANGES[answer]
        bound = int(rule.value[0])
        if rule.operator == "gte":
            all_ok, none_ok = low >= bound, high < bound
        else:
            all_ok, none_ok = high <= bound, low > bound
        return Outcome.PASS if all_ok else Outcome.FAIL if none_ok else Outcome.UNKNOWN
    if answer in rule.value:
        return Outcome.PASS
    return Outcome.UNKNOWN if answer in PENDING else Outcome.FAIL


def mc04_eligibility(s: Service, p: MatchingProfile) -> Check:
    answers = {
        "age": p.age_band,
        "citizenship": p.citizenship,
        "income": p.income_band,
        "oku": p.oku_status,
        "diagnosis": p.diagnosis_status,
        "referral": p.referral_status,
    }
    outcomes: set[Outcome] = set()
    reasons: list[Reason] = []
    for rule in s.rules:
        answer = answers[rule.attribute]
        if rule.operator == "unknown":
            outcome = Outcome.UNKNOWN
        elif answer is None or answer in NOT_STATED:
            outcome = Outcome.NOT_APPLIED
            reasons.append(Reason(f"ASK_{rule.attribute.upper()}"))
        else:
            outcome = _rule_outcome(rule, answer)
        if outcome is Outcome.UNKNOWN:
            reasons.append(Reason("UNKNOWN_ELIGIBILITY", {"attribute": rule.attribute}))
        outcomes.add(outcome)
    for worst in (Outcome.FAIL, Outcome.UNKNOWN, Outcome.NOT_APPLIED):
        if worst in outcomes:
            return Check("MC-04", worst, tuple(reasons))
    return Check("MC-04", Outcome.PASS)


def mc05_access(s: Service, p: MatchingProfile) -> Check:
    access = Outcome.PASS if s.home_based else any_of(s.step_free, s.transport)
    if p.mobility in NOT_STATED:
        ask = () if access is Outcome.PASS else (Reason("ASK_MOBILITY"),)
        return Check("MC-05", Outcome.NOT_APPLIED, ask)
    if p.mobility not in ("WHEELCHAIR", "MOSTLY_BED"):
        return Check("MC-05", Outcome.PASS)
    return Check("MC-05", access, (Reason("UNKNOWN_ACCESS"),) if access is Outcome.UNKNOWN else ())


def mc06_care(s: Service, p: MatchingProfile, config: RankingConfig) -> list[Check]:
    """Nursing and secure dementia care. Two checks, because each has its own answer."""

    def check(
        answer: str, applies_when: str, categories: list[str] | None, capability: str, ask: str
    ) -> Check:
        in_scope = categories is None or bool(set(categories) & set(s.categories))
        offered = any_of(getattr(s, capability))
        if not in_scope:
            return Check("MC-06", Outcome.PASS)
        if answer in NOT_STATED:
            return Check("MC-06", Outcome.NOT_APPLIED, () if offered is Outcome.PASS else (Reason(ask),))
        if answer != applies_when:
            return Check("MC-06", Outcome.PASS)
        unknown = (Reason("UNKNOWN_CARE", {"capability": capability}),)
        return Check("MC-06", offered, unknown if offered is Outcome.UNKNOWN else ())

    q = config.parameters
    return [
        check(p.nursing_need, "YES", q["nursing_rule_categories"], "nursing_care", "ASK_NURSING"),
        check(p.wandering, "OFTEN", q["secure_care_categories"], "secure_environment", "ASK_WANDERING"),
    ]


def mc07_free(s: Service, p: MatchingProfile) -> Check:
    if p.budget_band != "FREE_ONLY" or s.cost_unit == "free" or s.subsidy_accepted == "yes":
        return Check("MC-07", Outcome.PASS)
    if s.cost_unit == "unknown":
        return Check("MC-07", Outcome.UNKNOWN)
    if s.subsidy_accepted == "unknown":
        return Check("MC-07", Outcome.UNKNOWN, (Reason("UNKNOWN_SUBSIDY"),))
    return Check("MC-07", Outcome.FAIL)


def run_filters(
    s: Service,
    p: MatchingProfile,
    approved: frozenset[str],
    config: RankingConfig,
    today: date,
    relaxed_km: int | None,
) -> list[Check]:
    return [
        mc01_listed(s, config, today),
        mc02_category(s, approved),
        mc03_distance(s, p, relaxed_km),
        mc04_eligibility(s, p),
        mc05_access(s, p),
        *mc06_care(s, p, config),
        mc07_free(s, p),
    ]
