from app.core.db import Row
from app.domain.engine.types import EligibilityRule, Service
from app.modules.directory.schemas import ServiceDetail, ServiceSummary

CAPABILITIES = [
    "step_free",
    "transport",
    "nursing_care",
    "dementia_trained",
    "secure_environment",
    "personal_care",
]


def to_engine(r: Row) -> Service:
    return Service(
        id=r["id"],
        categories=(r["category_code"], *r["also_provides"]),
        distance_km=r["distance_km"],
        covers_area=r["covers_area"],
        last_verified_at=r["last_verified_at"],
        home_based=r["home_based"],
        status=r["status"],
        verification_status=r["verification_status"],
        **{k: r[k] for k in CAPABILITIES},
        stages_served=tuple(r["stages_served"]) if r["stages_served"] else None,
        languages=tuple(r["languages"]),
        schedule=tuple(r["schedule"]),
        cost_min=r["cost_min"],
        cost_max=r["cost_max"],
        cost_unit=r["cost_unit"],
        subsidy_accepted=r["subsidy_accepted"],
        rules=tuple(EligibilityRule(x["attribute"], x["operator"], tuple(x["value"])) for x in r["rules"]),
    )


def to_summary(r: Row) -> ServiceSummary:
    return ServiceSummary.model_validate({k: r[k] for k in ServiceSummary.model_fields})


def to_detail(r: Row) -> ServiceDetail:
    unknown = [k for k in (*CAPABILITIES, "subsidy_accepted") if r[k] == "unknown"]
    unknown += [k for k in ("languages", "schedule", "stages_served") if not r[k]]
    if r["cost_unit"] == "unknown":
        unknown.append("cost")
    unknown += [f"rule_{x['attribute']}" for x in r["rules"] if x["operator"] == "unknown"]
    fields = {k: r[k] for k in ServiceDetail.model_fields if k != "unknown_fields"}
    return ServiceDetail(**fields, unknown_fields=unknown)
