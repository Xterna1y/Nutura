"""Supabase token checks, using a shared secret so no network is needed."""

import time

import jwt
import pytest
from fastapi.security import HTTPAuthorizationCredentials

from app.core.auth import current_user
from app.core.config import Settings
from app.core.errors import AppError

SECRET = "a-test-secret-that-is-long-enough-for-hs256"
URL = "https://project.supabase.co"
CLAIMS = {"sub": "0b5f7e0e-9a43-4c8a-8f0f-5f6f3b1d2c3a", "aud": "authenticated", "iss": f"{URL}/auth/v1"}


def check(token: str, secret: str = SECRET):
    settings = Settings(_env_file=None, auth_mode="supabase", supabase_url=URL, supabase_jwt_secret=secret)
    return current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials=token), settings)


def sign(key=SECRET, **changes):
    return jwt.encode({**CLAIMS, "exp": time.time() + 60, **changes}, key, algorithm="HS256")


def test_valid_token():
    assert check(sign()).id == CLAIMS["sub"]


@pytest.mark.parametrize(
    "token",
    [
        sign(exp=time.time() - 60),
        sign(aud="anon"),
        sign(iss="https://other.supabase.co/auth/v1"),
        sign(key="another-secret-that-is-also-long-enough"),
        jwt.encode({**CLAIMS, "exp": time.time() + 60}, None, algorithm="none"),
        "dev:aina@example.com",
        "nonsense",
    ],
)
def test_bad_tokens(token):
    with pytest.raises(AppError) as e:
        check(token)
    assert e.value.status == 401


def test_shared_secret_tokens_are_refused_when_not_enabled():
    with pytest.raises(AppError):
        check(sign(), secret="")
