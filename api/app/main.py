from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core import errors
from app.core.config import get_settings
from app.modules.directory.router import router as directory
from app.modules.home.router import router as home
from app.modules.profile.router import router as profile
from app.modules.recommendations.router import router as recommendations


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="NUTURA API",
        version="0.1.0",
        responses={
            401: {"model": errors.ErrorEnvelope},
            403: {"model": errors.ErrorEnvelope},
            404: {"model": errors.ErrorEnvelope},
            422: {"model": errors.ErrorEnvelope},
        },
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )
    errors.install(app)

    v1 = APIRouter(prefix="/v1")

    @v1.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok", "data_mode": settings.data_mode, "auth_mode": settings.auth_mode}

    for router in (profile, recommendations, directory, home):
        v1.include_router(router)
    app.include_router(v1)
    return app


app = create_app()
