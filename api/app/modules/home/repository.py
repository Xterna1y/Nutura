"""Rooms, assessments and concerns. Owner: Reo."""

import uuid
from typing import Any, Protocol

from psycopg.types.json import Jsonb

from app.core.db import MemoryStore, Row, Session


class HomeRepository(Protocol):
    def add_assessment(
        self, room_type: str, model_version: str, detections: list[Row], concerns: list[Row]
    ) -> tuple[str, list[Row]]: ...
    def get_concern(self, concern_id: str) -> Row | None: ...
    def set_status(self, concern_id: str, status: str) -> None: ...
    def mark_room_fresh(self, room_id: str) -> None: ...
    def active_concerns(self) -> list[Row]:
        """Confirmed concerns in fresh rooms: the only ones that may boost a service."""


class MemoryHome:
    def __init__(self, store: MemoryStore, user_id: str):
        self.store, self.user_id = store, user_id

    def add_assessment(
        self, room_type: str, model_version: str, detections: list[Row], concerns: list[Row]
    ) -> tuple[str, list[Row]]:
        new_room = {"id": str(uuid.uuid4()), "user_id": self.user_id, "state": "not_assessed"}
        room = self.store.rooms.setdefault((self.user_id, room_type), new_room)
        assessment_id = str(uuid.uuid4())
        self.store.assessments[assessment_id] = {"id": assessment_id, "room_id": room["id"]}
        self.store.detections[assessment_id] = detections
        rows = []
        for c in concerns:
            row = {
                **c,
                "id": str(uuid.uuid4()),
                "user_id": self.user_id,
                "room_id": room["id"],
                "room_type": room_type,
            }
            self.store.concerns[row["id"]] = row
            rows.append(row)
        return assessment_id, rows

    def get_concern(self, concern_id: str) -> Row | None:
        row = self.store.concerns.get(concern_id)
        return dict(row) if row and row["user_id"] == self.user_id else None

    def set_status(self, concern_id: str, status: str) -> None:
        self.store.concerns[concern_id]["status"] = status

    def mark_room_fresh(self, room_id: str) -> None:
        for room in self.store.rooms.values():
            if room["id"] == room_id:
                room["state"] = "fresh"

    def active_concerns(self) -> list[Row]:
        fresh = {r["id"] for r in self.store.rooms.values() if r["state"] == "fresh"}
        return [
            c
            for c in self.store.concerns.values()
            if c["user_id"] == self.user_id and c["status"] == "confirmed" and c["room_id"] in fresh
        ]


_CONCERN = """select c.id::text, c.room_id::text, r.room_type, c.concern_code, c.source, c.status
              from concern c join room r on r.id = c.room_id where c.user_id = %s """


class PostgresHome:
    def __init__(self, conn: Any, user_id: str):
        self.conn, self.user_id = conn, user_id

    def add_assessment(
        self, room_type: str, model_version: str, detections: list[Row], concerns: list[Row]
    ) -> tuple[str, list[Row]]:
        run = self.conn.execute
        home = run(
            """insert into home_profile (user_id) values (%s)
               on conflict (user_id) do update set user_id = excluded.user_id returning id""",
            [self.user_id],
        ).fetchone()["id"]
        room = run(
            """insert into room (user_id, home_id, room_type) values (%s, %s, %s)
               on conflict (home_id, room_type) do update set last_assessed_at = now() returning id::text""",
            [self.user_id, home, room_type],
        ).fetchone()["id"]
        assessment = run(
            """insert into assessment (user_id, room_id, status, model_version)
               values (%s, %s, 'completed', %s) returning id::text""",
            [self.user_id, room, model_version],
        ).fetchone()["id"]
        for d in detections:
            run(
                "insert into detection (assessment_id, class, confidence, box) values (%s, %s, %s, %s)",
                [assessment, d["label"], d["confidence"], Jsonb(d["box"])],
            )
        rows = []
        for c in concerns:
            new = run(
                """insert into concern (user_id, room_id, assessment_id, concern_code, source, status)
                   values (%s, %s, %s, %s, %s, %s) returning id::text""",
                [self.user_id, room, assessment, c["concern_code"], c["source"], c["status"]],
            ).fetchone()
            rows.append({**c, "id": new["id"], "room_id": room, "room_type": room_type})
        return assessment, rows

    def get_concern(self, concern_id: str) -> Row | None:
        return self.conn.execute(_CONCERN + "and c.id = %s", [self.user_id, concern_id]).fetchone()

    def set_status(self, concern_id: str, status: str) -> None:
        self.conn.execute(
            "update concern set status = %s where id = %s and user_id = %s",
            [status, concern_id, self.user_id],
        )

    def mark_room_fresh(self, room_id: str) -> None:
        self.conn.execute(
            "update room set state = 'fresh', last_assessed_at = now() where id = %s and user_id = %s",
            [room_id, self.user_id],
        )

    def active_concerns(self) -> list[Row]:
        return self.conn.execute(
            _CONCERN + "and c.status = 'confirmed' and r.state = 'fresh'", [self.user_id]
        ).fetchall()


def home_repository(session: Session) -> HomeRepository:
    if session.conn:
        return PostgresHome(session.conn, session.user_id)
    return MemoryHome(session.store, session.user_id)
