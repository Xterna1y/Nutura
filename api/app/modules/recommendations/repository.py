"""Recommendation runs. A run is a snapshot: only its status ever changes. Owner: Ki Hurn."""

import uuid
from typing import Any, Protocol

from psycopg.types.json import Jsonb

from app.core import codes
from app.core.db import MemoryStore, Row, Session
from app.domain.engine.types import RankingConfig


class RecommendationRepository(Protocol):
    def active_config(self) -> RankingConfig: ...
    def add_run(self, run: Row, items: list[Row], concern_ids: list[str]) -> str: ...
    def latest(self) -> Row | None: ...
    def mark_outdated(self) -> None: ...


class MemoryRuns:
    def __init__(self, store: MemoryStore, user_id: str):
        self.store, self.user_id = store, user_id

    def active_config(self) -> RankingConfig:
        return RankingConfig(**codes.load("ranking_config"))

    def _mine(self) -> list[Row]:
        return [r for r in self.store.runs if r["user_id"] == self.user_id]

    def add_run(self, run: Row, items: list[Row], concern_ids: list[str]) -> str:
        self.mark_outdated()
        row = {**run, "id": str(uuid.uuid4()), "user_id": self.user_id, "status": "current"}
        self.store.runs.append(row)
        return row["id"]

    def latest(self) -> Row | None:
        mine = self._mine()
        return mine[-1] if mine else None

    def mark_outdated(self) -> None:
        for r in self._mine():
            r["status"] = "outdated"


class PostgresRuns:
    def __init__(self, conn: Any, user_id: str):
        self.conn, self.user_id = conn, user_id

    def active_config(self) -> RankingConfig:
        row = self.conn.execute(
            "select version, weights, parameters from ranking_config where is_active"
        ).fetchone()
        return RankingConfig(**row)

    def add_run(self, run: Row, items: list[Row], concern_ids: list[str]) -> str:
        self.mark_outdated()
        run_id = self.conn.execute(
            """insert into recommendation_run (user_id, profile_version_id, config_version,
                 algorithm_version, approved_categories, snapshot)
               values (%s, %s, %s, %s, %s, %s) returning id::text""",
            [
                self.user_id,
                run["profile_version_id"],
                run["config_version"],
                run["algorithm_version"],
                run["approved_categories"],
                Jsonb(run["snapshot"]),
            ],
        ).fetchone()["id"]
        with self.conn.cursor() as cur:
            cur.executemany(
                """insert into recommendation_item (run_id, service_id, "group", rank, base_score, boost,
                     criterion_scores, reasons) values (%s, %s, %s, %s, %s, %s, %s, %s)""",
                [
                    [
                        run_id,
                        i["service_id"],
                        i["group"],
                        i["rank"],
                        i["base_score"],
                        i["boost"],
                        Jsonb(i["criterion_scores"]),
                        Jsonb(i["reasons"]),
                    ]
                    for i in items
                ],
            )
            cur.executemany(
                "insert into run_concern (run_id, concern_id) values (%s, %s)",
                [[run_id, c] for c in concern_ids],
            )
        return run_id

    def latest(self) -> Row | None:
        return self.conn.execute(
            """select id::text, status, profile_version_id::text, config_version, algorithm_version,
                 approved_categories, snapshot
               from recommendation_run where user_id = %s order by created_at desc, id desc limit 1""",
            [self.user_id],
        ).fetchone()

    def mark_outdated(self) -> None:
        self.conn.execute(
            "update recommendation_run set status = 'outdated' where user_id = %s and status = 'current'",
            [self.user_id],
        )


def recommendation_repository(session: Session) -> RecommendationRepository:
    if session.conn:
        return PostgresRuns(session.conn, session.user_id)
    return MemoryRuns(session.store, session.user_id)
