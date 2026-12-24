"""Settings, read from environment variables or api/.env."""

import sys
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

API_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = API_DIR.parent

# Lets the API call the worker package (repo root) directly for the demo.
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=API_DIR / ".env", extra="ignore")

    data_mode: Literal["memory", "postgres"] = "memory"
    # Which services memory mode holds. Postgres holds whatever was loaded into it.
    seed_services: Literal["demo", "real"] = "demo"
    auth_mode: Literal["dev", "supabase"] = "dev"
    database_url: str = ""
    supabase_url: str = ""
    supabase_jwt_secret: str = ""
    # Photos of places. Blank means no photos. Google gives 1,000 free a month, then charges.
    google_maps_api_key: str = ""
    google_photos_per_day: int = 30
    cv_backend: Literal["stub", "yolo"] = "stub"
    cors_origins: str = "http://localhost:8081"

    @model_validator(mode="after")
    def check_combination(self) -> "Settings":
        if self.data_mode == "postgres" and not self.database_url:
            raise ValueError("DATA_MODE=postgres needs DATABASE_URL")
        if self.auth_mode == "supabase" and not self.supabase_url:
            raise ValueError("AUTH_MODE=supabase needs SUPABASE_URL")
        # Dev tokens are not checked, so they must never guard a real database.
        if self.data_mode == "postgres" and self.auth_mode == "dev":
            raise ValueError("DATA_MODE=postgres needs AUTH_MODE=supabase")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
