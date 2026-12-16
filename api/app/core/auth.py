"""Turns the Authorization header into a user."""

import uuid
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Any

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.errors import AppError

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class User:
    id: str
    claims: dict[str, Any]


def _unauthorized() -> AppError:
    return AppError(401, "UNAUTHORIZED", "Please sign in again")


@lru_cache
def _jwks(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{url}/auth/v1/.well-known/jwks.json", cache_keys=True)


def _verify_supabase(token: str, s: Settings) -> dict[str, Any]:
    url = s.supabase_url.rstrip("/")
    # The header only picks which of our own keys to use. Each key accepts only its own algorithm.
    alg = jwt.get_unverified_header(token).get("alg")
    if alg not in ("HS256", "ES256", "RS256"):
        raise jwt.InvalidAlgorithmError(f"unsupported algorithm: {alg}")
    if alg == "HS256":
        if not s.supabase_jwt_secret:
            raise jwt.InvalidTokenError("shared-secret tokens are not enabled")
        key: Any = s.supabase_jwt_secret
        algorithms = ["HS256"]
    else:
        key = _jwks(url).get_signing_key_from_jwt(token).key
        algorithms = ["ES256", "RS256"]
    return jwt.decode(
        token,
        key,
        algorithms=algorithms,
        audience="authenticated",
        issuer=f"{url}/auth/v1",
        options={"require": ["exp", "sub"]},
    )


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    if credentials is None:
        raise _unauthorized()
    token = credentials.credentials

    if settings.auth_mode == "dev":
        prefix, _, email = token.partition(":")
        if prefix != "dev" or not email:
            raise _unauthorized()
        user_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"nutura-dev:{email.strip().lower()}"))
        return User(user_id, {"sub": user_id, "role": "authenticated"})

    try:
        claims = _verify_supabase(token, settings)
    except (jwt.PyJWTError, ValueError) as exc:
        raise _unauthorized() from exc
    return User(claims["sub"], claims)


CurrentUser = Annotated[User, Depends(current_user)]
