import json
import os
from datetime import date

import pytest

# Tests never read a developer's api/.env settings. DB tests opt in through TEST_DATABASE_URL.
os.environ.update(DATA_MODE="memory", AUTH_MODE="dev", CV_BACKEND="stub", DATABASE_URL="")

from fastapi.testclient import TestClient  # noqa: E402

from app.core import codes, db  # noqa: E402
from app.core.config import REPO_ROOT  # noqa: E402
from app.domain.engine.types import RankingConfig  # noqa: E402
from app.domain.profile import MatchingProfile  # noqa: E402
from app.main import app  # noqa: E402

TODAY = date(2026, 12, 16)


@pytest.fixture
def example() -> dict:
    return json.loads((REPO_ROOT / "contracts/fixtures/example_profile.json").read_text())


@pytest.fixture
def profile(example) -> MatchingProfile:
    return MatchingProfile(**example)


@pytest.fixture
def config() -> RankingConfig:
    return RankingConfig(**codes.load("ranking_config"))


@pytest.fixture
def client() -> TestClient:
    """Signed in as a demo caregiver who has given general consent."""
    db.reset_memory()
    c = TestClient(app, headers={"Authorization": "Bearer dev:aina@example.com"})
    c.post("/v1/consents", json={"purpose": "general", "notice_version": "1", "granted": True})
    return c
