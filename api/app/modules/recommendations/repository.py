"""Recommendation runs. A run is a snapshot: only its status ever changes. Owner: Ki Hurn.

A run is stored as in Figure 4.3: the run, one row per item and one row per reason.
"""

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
            "select version_no as version, weights, params as parameters "
            "from ranking_config_version where is_active"
        ).fetchone()
        return RankingConfig(**row)

    def add_run(self, run: Row, items: list[Row], concern_ids: list[str]) -> str:
        self.mark_outdated()
        result = run["result"]
        run_id = self.conn.execute(
            """insert into recommendation_run (account_id, profile_version_id, config_version_id,
                 algorithm_version, approved_categories, relaxation, suggested_categories)
               select %s, %s, c.id, %s, %s, %s, %s from ranking_config_version c where c.version_no = %s
               returning id::text""",
            [
                self.user_id,
                run["profile_version_id"],
                run["algorithm_version"],
                run["approved_categories"],
                Jsonb(
                    {
                        "relaxed_distance_km": run["relaxed_distance_km"],
                        "options": result["relaxation_options"],
                    }
                ),
                Jsonb(result["suggested_categories"]),
                run["config_version"],
            ],
        ).fetchone()["id"]
        for i in items:
            item_id = self.conn.execute(
                """insert into recommendation_item (run_id, service_id, result_group, rank, service_snapshot,
                     distance_km, score, score_breakdown, home_boost)
                   values (%s, %s, %s, %s, %s, %s, round(%s::numeric, 4), %s, round(%s::numeric, 4))
                   returning id""",
                [
                    run_id,
                    i["service_id"],
                    i["group"],
                    i["rank"],
                    Jsonb(i["service"]),
                    i["distance_km"],
                    i["base_score"] + i["boost"],
                    # base and display keep the exact numbers the caregiver saw.
                    Jsonb(
                        {
                            "criteria": i["criterion_scores"],
                            "base": i["base_score"],
                            "display": i["display_score"],
                        }
                    ),
                    i["boost"],
                ],
            ).fetchone()["id"]
            with self.conn.cursor() as cur:
                cur.executemany(
                    """insert into item_reason (item_id, position, reason_code, kind, params)
                       values (%s, %s, %s, (select kind from reason_code where code = %s), %s)""",
                    [
                        [item_id, n, r["code"], r["code"], Jsonb(r["params"])]
                        for n, r in enumerate(i["reasons"])
                    ],
                )
        with self.conn.cursor() as cur:
            cur.executemany(
                "insert into run_concern (run_id, concern_id) values (%s, %s)",
                [[run_id, c] for c in concern_ids],
            )
        return run_id

    def latest(self) -> Row | None:
        run = self.conn.execute(
            """select r.id::text, r.status, r.profile_version_id::text, c.version_no as config_version,
                 r.algorithm_version, r.approved_categories, r.relaxation, r.suggested_categories
               from recommendation_run r join ranking_config_version c on c.id = r.config_version_id
               where r.account_id = %s
               -- created_at is when the request started, so a request that waited can look older.
               order by (r.status = 'current') desc, r.created_at desc, r.id desc limit 1""",
            [self.user_id],
        ).fetchone()
        if run is None:
            return None
        items = self.conn.execute(
            """select i.result_group, i.service_id::text, i.rank, i.service_snapshot, i.distance_km::float,
                 i.home_boost::float as boost, i.score_breakdown,
                 coalesce(jsonb_agg(jsonb_build_object('code', x.reason_code, 'params', x.params)
                                    order by x.position) filter (where x.id is not null), '[]') as reasons
               from recommendation_item i left join item_reason x on x.item_id = i.id
               where i.run_id = %s group by i.id order by i.rank""",
            [run["id"]],
        ).fetchall()
        groups: dict[str, list[Row]] = {"confirmed": [], "unconfirmed": []}
        for i in items:
            groups[i["result_group"]].append(
                {
                    "service_id": i["service_id"],
                    "service": i["service_snapshot"],
                    "rank": i["rank"],
                    "display_score": i["score_breakdown"]["display"],
                    "base_score": i["score_breakdown"]["base"],
                    "boost": i["boost"],
                    "distance_km": i["distance_km"],
                    "reasons": i["reasons"],
                }
            )
        relaxation, suggested = run.pop("relaxation"), run.pop("suggested_categories")
        return {
            **run,
            "relaxed_distance_km": relaxation["relaxed_distance_km"],
            "result": {
                **groups,
                "suggested_categories": suggested,
                "relaxation_options": relaxation["options"],
            },
        }

    def mark_outdated(self) -> None:
        self.conn.execute(
            "update recommendation_run set status = 'outdated' where account_id = %s and status = 'current'",
            [self.user_id],
        )


def recommendation_repository(session: Session) -> RecommendationRepository:
    if session.conn:
        return PostgresRuns(session.conn, session.user_id)
    return MemoryRuns(session.store, session.user_id)
