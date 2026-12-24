from fastapi import APIRouter

from app.core.db import DataSession
from app.core.errors import not_found
from app.modules.recommendations import service
from app.modules.recommendations.repository import recommendation_repository
from app.modules.recommendations.schemas import RecommendationIn, RunOut

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.post("", status_code=201)
def create(body: RecommendationIn, session: DataSession) -> RunOut:
    return service.create_run(session, body)


@router.get("/current")
def current(session: DataSession) -> RunOut:
    run = recommendation_repository(session).latest()
    if run is None:
        raise not_found("Recommendation")
    return service.to_out(session, run)
