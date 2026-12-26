"""Weighted criteria WC-01 to WC-06, each scored 0 to 1. Owner: Yusri."""

from datetime import date

from app.domain.engine.filters import NOT_STATED, distance_limit, months_before
from app.domain.engine.types import RankingConfig, Reason, Score, Service
from app.domain.profile import MatchingProfile

TRI = {"yes": 1.0, "unknown": 0.5, "no": 0.0}
BUDGET_ORDER = ["FREE_ONLY", "U500", "RM500_1500", "RM1500_3000", "O3000"]


def wc01_need_fit(s: Service, p: MatchingProfile, approved: frozenset[str], config: RankingConfig) -> Score:
    q = config.parameters
    weight = {c: 1.0 if c in p.categories_sought else q["suggested_category_weight"] for c in approved}
    covered = [c for c in s.categories if c in approved]
    # Share of everything approved. This reading reproduces the handover's worked example.
    coverage = sum(weight[c] for c in covered) / sum(weight.values())

    needs = [TRI[s.dementia_trained]]
    if p.personal_care in ("SOME", "FULL"):
        needs.append(TRI[s.personal_care])
    if p.wandering in ("SOMETIMES", "OFTEN"):
        needs.append(TRI[s.secure_environment])
    if p.nursing_need == "YES":
        needs.append(TRI[s.nursing_care])
    if p.stage not in NOT_STATED:
        needs.append(0.5 if s.stages_served is None else float(p.stage in s.stages_served))
    capability = sum(needs) / len(needs)

    best = max(covered, key=lambda c: weight[c])
    reasons = [Reason("MATCHED_CATEGORY", {"category": best})]
    if s.dementia_trained == "yes":
        reasons.append(Reason("MATCHED_DEMENTIA_CARE"))
    return Score(
        "WC-01", q["coverage_weight"] * coverage + q["capability_weight"] * capability, tuple(reasons)
    )


def wc02_proximity(s: Service, p: MatchingProfile, config: RankingConfig, relaxed_km: int | None) -> Score:
    if s.comes_to_home:
        return Score("WC-02", 1.0, (Reason("MATCHED_HOME_BASED"),))
    assert s.distance_km is not None  # MC-03 has already excluded these
    # Past the distance they chose, MC-03 adds RELAXED_DISTANCE instead (decision 11).
    chosen = p.distance_limit_km
    fits = chosen == "ANY" or s.distance_km <= chosen
    near = (Reason("MATCHED_DISTANCE", {"km": round(s.distance_km, 1)}),) if fits else ()
    if s.transport == "yes" and p.can_escort in ("SOMETIMES", "NO"):
        return Score("WC-02", 1.0, near)
    limit = distance_limit(p, relaxed_km) or config.parameters["any_distance_km"]
    return Score("WC-02", max(0.0, 1 - s.distance_km / limit), near)


def _fee_band(monthly: float) -> int:
    return 1 if monthly < 500 else 2 if monthly <= 1500 else 3 if monthly <= 3000 else 4


def wc03_affordability(s: Service, p: MatchingProfile) -> Score:
    fee = s.cost_max if s.cost_max is not None else s.cost_min
    reasons: tuple[Reason, ...]
    if s.cost_unit == "free":
        return Score("WC-03", 1.0, (Reason("MATCHED_FREE"),))
    if p.budget_band in NOT_STATED:
        return Score("WC-03", None, (Reason("ASK_BUDGET"),))
    if s.cost_unit == "unknown" or fee is None:
        value, reasons = 0.5, (Reason("UNKNOWN_COST"),)
    elif s.cost_unit != "per_month":
        value, reasons = 0.5, (Reason("UNKNOWN_COST_UNIT", {"unit": s.cost_unit}),)
    else:
        over = _fee_band(fee) - BUDGET_ORDER.index(p.budget_band)
        value = 1.0 if over <= 0 else 0.4 if over == 1 else 0.0
        reasons = (Reason("MATCHED_BUDGET" if over <= 0 else "UNMET_BUDGET"),)
    # RM5,000 a month is the JKM allowance limit the report cites (decision 44).
    if p.income_band == "RM5000_OR_LESS" and s.subsidy_accepted == "yes":
        value = min(1.0, value + 0.1)
    return Score("WC-03", value, reasons)


def wc04_language(s: Service, p: MatchingProfile) -> Score:
    if not p.languages or "ANY" in p.languages:
        return Score("WC-04", None)
    if not s.languages:
        return Score("WC-04", 0.5, (Reason("UNKNOWN_LANGUAGE"),))
    shared = sorted(set(p.languages) & set(s.languages))
    if shared:
        return Score("WC-04", 1.0, (Reason("MATCHED_LANGUAGE", {"languages": shared}),))
    return Score("WC-04", 0.0, (Reason("UNMET_LANGUAGE"),))


def wc05_schedule(s: Service, p: MatchingProfile, config: RankingConfig) -> Score:
    exempt = set(config.parameters["schedule_exempt_categories"])
    if not p.schedule_slots or "FLEXIBLE" in p.schedule_slots or set(s.categories) <= exempt:
        return Score("WC-05", None)
    if not s.schedule:
        return Score("WC-05", 0.5, (Reason("UNKNOWN_SCHEDULE"),))
    covered = [x for x in p.schedule_slots if x in s.schedule or "H24" in s.schedule]
    share = len(covered) / len(p.schedule_slots)
    return Score("WC-05", share, (Reason("MATCHED_SCHEDULE" if share == 1 else "UNMET_SCHEDULE"),))


def wc06_recency(s: Service, config: RankingConfig, today: date) -> Score:
    if s.last_verified_at is None:
        return Score("WC-06", 0.0)
    for months, value in config.parameters["recency_steps"]:
        if s.last_verified_at >= months_before(today, months):
            return Score("WC-06", value)
    return Score("WC-06", 0.0)


def run_scoring(
    s: Service,
    p: MatchingProfile,
    approved: frozenset[str],
    config: RankingConfig,
    today: date,
    relaxed_km: int | None,
) -> list[Score]:
    return [
        wc01_need_fit(s, p, approved, config),
        wc02_proximity(s, p, config, relaxed_km),
        wc03_affordability(s, p),
        wc04_language(s, p),
        wc05_schedule(s, p, config),
        wc06_recency(s, config, today),
    ]


def combine(scores: list[Score], weights: dict[str, float]) -> float:
    """S = sum(w * s) / sum(w), over the criteria that apply."""
    used = [(weights[x.criterion], x.value) for x in scores if x.value is not None]
    return sum(w * v for w, v in used) / sum(w for w, _ in used)
