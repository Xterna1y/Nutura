from uuid import UUID

from fastapi import APIRouter

from app.core.db import DataSession
from app.core.errors import not_found
from app.modules.directory.repository import directory_repository
from app.modules.directory.schemas import ServiceDetail
from app.modules.directory.service import to_detail

router = APIRouter(tags=["directory"])


@router.get("/services/{service_id}")
def get_service(service_id: UUID, session: DataSession) -> ServiceDetail:
    row = directory_repository(session).get(str(service_id))
    if row is None:
        raise not_found("Service")
    return to_detail(row)
