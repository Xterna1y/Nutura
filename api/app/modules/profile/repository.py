"""Profile versions and consent. Owner: Ki Hurn."""

import uuid
from datetime import UTC, datetime
from typing import Any, Protocol

from psycopg.types.json import Jsonb

from app.core.db import MemoryStore, Row, Session


class ProfileRepository(Protocol):
    def add_version(self, profile: dict[str, Any]) -> Row: ...
    def get_version(self, version_id: str) -> Row | None: ...
    def set_consent(self, purpose: str, notice_version: str, granted: bool) -> Row | None: ...
    def has_consent(self, purpose: str) -> bool: ...


class MemoryProfiles:
    def __init__(self, store: MemoryStore, user_id: str):
        self.store, self.user_id = store, user_id

    def add_version(self, profile: dict[str, Any]) -> Row:
        mine = [p for p in self.store.profiles.values() if p["user_id"] == self.user_id]
        for p in mine:
            p["is_current"] = False
        row: Row = {
            "id": str(uuid.uuid4()),
            "user_id": self.user_id,
            "version_no": len(mine) + 1,
            "matching_profile": profile,
            "is_current": True,
        }
        self.store.profiles[row["id"]] = row
        return row

    def get_version(self, version_id: str) -> Row | None:
        row = self.store.profiles.get(version_id)
        return row if row and row["user_id"] == self.user_id else None

    def set_consent(self, purpose: str, notice_version: str, granted: bool) -> Row | None:
        key, now = (self.user_id, purpose), datetime.now(UTC)
        if granted:
            self.store.consents[key] = {
                "purpose": purpose,
                "notice_version": notice_version,
                "granted_at": now,
                "withdrawn_at": None,
            }
        elif key in self.store.consents:
            self.store.consents[key]["withdrawn_at"] = now
        return self.store.consents.get(key)

    def has_consent(self, purpose: str) -> bool:
        row = self.store.consents.get((self.user_id, purpose))
        return bool(row and row["withdrawn_at"] is None)


class PostgresProfiles:
    def __init__(self, conn: Any, user_id: str):
        self.conn, self.user_id = conn, user_id

    def add_version(self, profile: dict[str, Any]) -> Row:
        # Locks the caller's account row so two quick saves cannot take the same version number.
        self.conn.execute("select 1 from caregiver_account where user_id = %s for update", [self.user_id])
        self.conn.execute(
            "update profile_version set is_current = false where user_id = %s and is_current", [self.user_id]
        )
        return self.conn.execute(
            """insert into profile_version (user_id, version_no, schema_version, matching_profile, is_current)
               select %s, coalesce(max(version_no), 0) + 1, %s, %s, true
               from profile_version where user_id = %s
               returning id::text, version_no, matching_profile""",
            [self.user_id, profile["schema_version"], Jsonb(profile), self.user_id],
        ).fetchone()

    def get_version(self, version_id: str) -> Row | None:
        return self.conn.execute(
            "select id::text, version_no, matching_profile, is_current from profile_version "
            "where id = %s and user_id = %s",
            [version_id, self.user_id],
        ).fetchone()

    def set_consent(self, purpose: str, notice_version: str, granted: bool) -> Row | None:
        # Withdraw first, so each grant is its own row and the history is kept.
        withdrawn = self.conn.execute(
            """update consent_record set withdrawn_at = now()
               where user_id = %s and purpose = %s and withdrawn_at is null
               returning purpose, notice_version, granted_at, withdrawn_at""",
            [self.user_id, purpose],
        ).fetchone()
        if not granted:
            return withdrawn
        return self.conn.execute(
            """insert into consent_record (user_id, purpose, notice_version) values (%s, %s, %s)
               returning purpose, notice_version, granted_at, withdrawn_at""",
            [self.user_id, purpose, notice_version],
        ).fetchone()

    def has_consent(self, purpose: str) -> bool:
        return (
            self.conn.execute(
                "select 1 from consent_record where user_id = %s and purpose = %s and withdrawn_at is null",
                [self.user_id, purpose],
            ).fetchone()
            is not None
        )


def profile_repository(session: Session) -> ProfileRepository:
    if session.conn:
        return PostgresProfiles(session.conn, session.user_id)
    return MemoryProfiles(session.store, session.user_id)
