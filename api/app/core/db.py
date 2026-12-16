"""One data session per request.

memory:   a dictionary store shared by the process.
postgres: a transaction that runs as the caller, so row-level security applies to every query.
"""

import json
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Annotated, Any

import psycopg
from fastapi import Depends
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.core.auth import CurrentUser
from app.core.config import get_settings

Row = dict[str, Any]


@dataclass
class MemoryStore:
    consents: dict[tuple[str, str], Row] = field(default_factory=dict)
    profiles: dict[str, Row] = field(default_factory=dict)
    runs: list[Row] = field(default_factory=list)
    rooms: dict[tuple[str, str], Row] = field(default_factory=dict)
    assessments: dict[str, Row] = field(default_factory=dict)
    concerns: dict[str, Row] = field(default_factory=dict)
    detections: dict[str, list[Row]] = field(default_factory=lambda: defaultdict(list))


@dataclass
class Session:
    user_id: str
    conn: psycopg.Connection[Any] | None
    store: MemoryStore


_store = MemoryStore()


def reset_memory() -> None:
    """Used by tests."""
    global _store
    _store = MemoryStore()


@lru_cache
def get_pool() -> ConnectionPool:
    return ConnectionPool(
        get_settings().database_url,
        min_size=1,
        max_size=5,
        open=True,
        # prepare_threshold=None keeps this working behind Supabase's connection pooler.
        kwargs={"row_factory": dict_row, "prepare_threshold": None},
    )


def get_session(user: CurrentUser) -> Iterator[Session]:
    if get_settings().data_mode == "memory":
        yield Session(user.id, None, _store)
        return
    # The transaction commits when the request succeeds and rolls back if it raises.
    with get_pool().connection() as conn:
        conn.execute("select set_config('request.jwt.claims', %s, true)", [json.dumps(user.claims)])
        conn.execute("set local role authenticated")
        conn.execute("insert into caregiver_account (user_id) values (%s) on conflict do nothing", [user.id])
        yield Session(user.id, conn, _store)


# scope="function" commits before the response is sent, so a client never sees a 201 for lost data.
DataSession = Annotated[Session, Depends(get_session, scope="function")]
