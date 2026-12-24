"""Profile versions and consent. Owner: Ki Hurn."""

import uuid
from datetime import UTC, datetime
from typing import Any, Protocol

from psycopg.types.json import Jsonb

from app.core.db import MemoryStore, Row, Session


class ProfileRepository(Protocol):
    def add_version(self, profile: dict[str, Any]) -> Row: ...
    def get_version(self, version_id: str) -> Row | None: ...
    def current_version(self) -> Row | None: ...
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

    def current_version(self) -> Row | None:
        mine = (p for p in self.store.profiles.values() if p["user_id"] == self.user_id)
        return next((p for p in mine if p["is_current"]), None)

    def set_consent(self, purpose: str, notice_version: str, granted: bool) -> Row | None:
        key, now = (self.user_id, purpose), datetime.now(UTC)
        if granted:
            self.store.consents[key] = {
                "purpose": purpose,
                "notice_version": notice_version,
                "granted_at": now,
                "withdrawn_at": None,
            }
        elif self.has_consent(purpose):
            self.store.consents[key]["withdrawn_at"] = now
        return self.store.consents.get(key)

    def has_consent(self, purpose: str) -> bool:
        row = self.store.consents.get((self.user_id, purpose))
        return bool(row and row["withdrawn_at"] is None)


# The API says home_photo; the database says home_media, because it covers video too (Figure 4.2).
_TO_DB = {"home_photo": "home_media"}
_CONSENT = """case consent_type when 'home_media' then 'home_photo' else consent_type end as purpose,
              policy_version as notice_version, given_at as granted_at, withdrawn_at"""


_VERSION = """select v.id::text, v.version_no, profile_answers(v.id) as matching_profile, v.is_current
              from care_profile_version v join care_recipient r on r.id = v.care_recipient_id
              where r.account_id = %s """


class PostgresProfiles:
    """Answers are stored in columns and child tables (Figure 4.2). profile_answers() in
    db/migrations/0009_match_diagrams.sql turns them back into the matching profile."""

    def __init__(self, conn: Any, user_id: str):
        self.conn, self.user_id = conn, user_id

    def _recipient(self) -> str:
        self.conn.execute(
            "insert into care_recipient (account_id) values (%s) on conflict (account_id) do nothing",
            [self.user_id],
        )
        return self.conn.execute(
            "select id from care_recipient where account_id = %s", [self.user_id]
        ).fetchone()["id"]

    def add_version(self, profile: dict[str, Any]) -> Row:
        new = self.conn.execute(
            "select add_care_profile_version(%s, %s) as id", [self._recipient(), Jsonb(profile)]
        ).fetchone()["id"]
        return self.conn.execute(
            "select id::text, version_no, profile_answers(id) as matching_profile "
            "from care_profile_version where id = %s",
            [new],
        ).fetchone()

    def get_version(self, version_id: str) -> Row | None:
        return self.conn.execute(_VERSION + "and v.id = %s", [self.user_id, version_id]).fetchone()

    def current_version(self) -> Row | None:
        return self.conn.execute(_VERSION + "and v.is_current", [self.user_id]).fetchone()

    def set_consent(self, purpose: str, notice_version: str, granted: bool) -> Row | None:
        kind = _TO_DB.get(purpose, purpose)
        # Withdraw first, so each grant is its own row and the history is kept.
        withdrawn = self.conn.execute(
            f"""update consent_record set withdrawn_at = clock_timestamp()
                where account_id = %s and consent_type = %s and withdrawn_at is null
                returning {_CONSENT}""",
            [self.user_id, kind],
        ).fetchone()
        if not granted:
            # Withdrawing again changes nothing and gives back the last withdrawal.
            return (
                withdrawn
                or self.conn.execute(
                    f"""select {_CONSENT} from consent_record where account_id = %s and consent_type = %s
                        order by given_at desc limit 1""",
                    [self.user_id, kind],
                ).fetchone()
            )
        return self.conn.execute(
            f"""insert into consent_record (account_id, consent_type, policy_version) values (%s, %s, %s)
                returning {_CONSENT}""",
            [self.user_id, kind, notice_version],
        ).fetchone()

    def has_consent(self, purpose: str) -> bool:
        return (
            self.conn.execute(
                "select 1 from consent_record "
                "where account_id = %s and consent_type = %s and status = 'given'",
                [self.user_id, _TO_DB.get(purpose, purpose)],
            ).fetchone()
            is not None
        )


def profile_repository(session: Session) -> ProfileRepository:
    if session.conn:
        return PostgresProfiles(session.conn, session.user_id)
    return MemoryProfiles(session.store, session.user_id)
