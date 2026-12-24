"""Upgrades a database from the first layout (0001-0006) and checks that no caregiver loses anything.

Works in its own temporary database next to the one in TEST_DATABASE_URL, and drops it at the end.
Skipped without TEST_DATABASE_URL.
"""

import json
import os
import random
import re
import uuid
from datetime import UTC, datetime

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core import codes
from app.core.config import REPO_ROOT
from app.domain.profile import MatchingProfile
from app.domain.rules import all_hold
from app.modules.directory.repository import MemoryDirectory
from app.modules.profile.repository import PostgresProfiles
from app.modules.profile.service import validate
from app.modules.recommendations.repository import PostgresRuns

DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="TEST_DATABASE_URL is not set")

MIGRATIONS = sorted((REPO_ROOT / "db/migrations").glob("*.sql"))
OLD = [f for f in MIGRATIONS if f.name < "0007"]
LATER = [f for f in MIGRATIONS if f.name >= "0007"]
POSTCODES = ["40000", "47301", "50000"]
JAN, FEB, MARCH = (datetime(2026, month, 1, 9, 30, tzinfo=UTC) for month in (1, 2, 3))


def safe_to_run_again(file) -> bool:
    return "safe to run again" in re.sub(r"\s*\n--\s*", " ", file.read_text(encoding="utf-8")).lower()


def load(url: str, sql: str) -> None:
    # A new connection for each file, as with psql -f.
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(sql)


@pytest.fixture
def url():
    name = f"{conninfo_to_dict(DATABASE_URL).get('dbname', 'postgres')}_migration_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(DATABASE_URL, autocommit=True) as server:
        try:
            server.execute(f'create database "{name}" template template0')
            yield make_conninfo(DATABASE_URL, dbname=name)
        finally:
            server.execute(f'drop database if exists "{name}" with (force)')


def load_shim(url: str) -> None:
    sql = (REPO_ROOT / "db/local/supabase_shim.sql").read_text(encoding="utf-8")
    with psycopg.connect(url) as conn:
        roles = [r[0] for r in conn.execute("select rolname from pg_roles")]
    for role in roles:  # shared by every database on the server
        sql = re.sub(rf"(?m)^create role {re.escape(role)}\b.*$", "", sql)
    load(url, sql)


# What the old API saved -----------------------------------------------------


def generated_profiles(count: int) -> list[dict]:
    """Random answers, saved the way the API saves them."""
    rng = random.Random(9)
    found = []
    for _ in range(count):
        answers: dict = {"area": {"postcode": rng.choice(POSTCODES)}}
        for q in codes.questions():
            if q["type"] == "postcode" or (not q["required"] and rng.random() < 0.5):
                continue
            if not all_hold(q.get("visible_when", []), answers) and rng.random() < 0.8:
                continue  # otherwise a leftover answer to a hidden question, which the API drops
            options = [o.get("value", o["code"]) for o in q["options"] if o["code"] != "SUGGEST"]
            if q["type"] == "multi":
                fewest = 0 if q["field"] == "categories_sought" else 1
                # With repeats, because the API accepts them.
                answers[q["field"]] = rng.choices(options, k=rng.randint(fewest, 4))
            else:
                answers[q["field"]] = rng.choice(options)
        if rng.random() < 0.5:
            answers["input_modes"] = {f: rng.choice(["VOICE", "TAP"]) for f in rng.sample(list(answers), 3)}
        found.append(validate(MatchingProfile(**answers), MemoryDirectory()))
    return found


def odd_profiles(example: dict) -> list[dict]:
    """Written by hand: each one is a valid profile, in a form the generator may miss."""

    def without(*fields: str, **changes) -> dict:
        return {k: v for k, v in {**example, **changes}.items() if k not in fields}

    optional = ("can_escort", "caregiver_break", "referral_status", "stage")
    return [
        example,
        # Only equipment, so the times question was never asked.
        without("schedule_slots", categories_sought=["EQUIPMENT_HOME_MOD"]),
        without(schedule_slots=[]),
        without("schema_version", "schedule_slots", "input_modes", *optional),
        without(**dict.fromkeys(optional)),
        without(categories_sought=[], languages=["ANY"], distance_limit_km="ANY", budget_band="O3000"),
        without(languages=["TAMIL", "ANY", "TAMIL"], budget_band="NOT_SURE", input_modes={}),
        without(schedule_slots=["WEEKEND", "EVENING", "WEEKEND"]),
    ]


def meaning(answers: dict) -> dict:
    """What the engine is given. The order and repeats of these two lists carry no meaning."""
    p = MatchingProfile(**answers).model_dump()
    return {**p, **{k: sorted(set(p[k])) for k in ("categories_sought", "languages")}}


def test_meaning_sees_a_changed_answer(example):
    assert meaning(example) != meaning({**example, "schedule_slots": []})
    assert meaning(example) != meaning({**example, "stage": None})


class OldData:
    """Rows in the first layout, and what must still be there after the upgrade."""

    def __init__(self, conn: psycopg.Connection, example: dict):
        self.conn = conn
        self.answers: dict[str, dict[str, dict]] = {}  # user -> version id -> answers
        self.consents: dict[str, list[tuple]] = {}
        self.results: dict[str, dict] = {}  # user -> the result their app shows
        self.items: list[tuple] = []
        self.add_directory()
        first, second, third = (self.add_user() for _ in range(3))
        self.first = first

        self.add_consent(first, "general", "1", JAN, FEB)
        self.add_consent(first, "general", "2", MARCH, None)
        self.add_consent(first, "home_photo", "1", JAN, None)
        self.add_consent(second, "general", "1", JAN, None)
        self.add_consent(second, "home_photo", "1", JAN, FEB)

        self.add_profiles(first, odd_profiles(example))
        self.add_profiles(second, generated_profiles(150))
        self.add_profiles(third, [example])
        self.add_home(first)
        self.add_run(first, "outdated", JAN)
        self.add_run(first, "current", FEB, concern=True)
        self.add_run(second, "outdated", JAN, empty=True)
        # Two quick requests could leave two current runs. The newest one counts.
        self.add_run(third, "current", JAN)
        self.add_run(third, "current", FEB)

    def add(self, table: str, **row) -> None:
        columns = ", ".join(f'"{c}"' for c in row)
        values = ", ".join(["%s"] * len(row))
        self.conn.execute(f"insert into {table} ({columns}) values ({values})", list(row.values()))

    def add_with_id(self, table: str, **row) -> str:
        new = str(uuid.uuid4())
        self.add(table, id=new, **row)
        return new

    def add_directory(self) -> None:
        for p in POSTCODES:
            self.add("postcode_centroid", postcode=p, area_code="A", area_name="A", geom="POINT(101.6 3.1)")
        config = codes.load("ranking_config")
        self.add("ranking_config", version=1, weights=Jsonb({}), parameters=Jsonb({}))
        self.add(
            "ranking_config",
            version=2,
            weights=Jsonb(config["weights"]),
            parameters=Jsonb(config["parameters"]),
            is_active=True,
        )
        provider = self.add_with_id("provider", name="Provider", phone="03-1234 5678")
        self.services = {}
        for status in ("active", "retired", "draft"):
            self.services[status] = service = self.add_with_id(
                "service",
                provider_id=provider,
                category_code="DAY_CARE",
                name_en=status,
                name_ms=status,
                location="POINT(101.6 3.1)",
                home_based=status == "active",
                step_free="yes",
                status=status,
                verification_status="unverified" if status == "draft" else "verified",
                last_verified_at=None if status == "draft" else "2026-01-31",
                source_type="website",
                address="1 Jalan Satu, 47301 Petaling Jaya",
                google_place_id="place",
            )
            self.add("service_language", service_id=service, language_code="TAMIL")
            self.add("service_schedule", service_id=service, slot_code="WEEKEND")
            self.add("service_coverage_area", service_id=service, area_code="A")
            self.add("service_eligibility_rule", service_id=service, attribute="age", operator="unknown")
            self.add("service_fact", service_id=service, field="phone", outcome="found", checked_by="engine")
        self.add(
            "service_cost",
            service_id=self.services["active"],
            amount_min=100,
            amount_max=250.5,
            unit="per_month",
            subsidy_accepted=True,
        )

    def add_user(self) -> str:
        user = str(uuid.uuid4())
        self.add("auth.users", id=user)
        self.add("caregiver_account", user_id=user, language="ms")
        self.answers[user], self.consents[user] = {}, []
        return user

    def add_consent(self, user, purpose, notice, given, withdrawn) -> None:
        self.add(
            "consent_record",
            user_id=user,
            purpose=purpose,
            notice_version=notice,
            granted_at=given,
            withdrawn_at=withdrawn,
        )
        self.consents[user].append((purpose, notice, given, withdrawn))

    def add_profiles(self, user: str, profiles: list[dict]) -> None:
        for n, answers in enumerate(profiles, start=1):
            version = self.add_with_id(
                "profile_version",
                user_id=user,
                version_no=n,
                schema_version="1.0",
                matching_profile=Jsonb(answers),
                is_current=n == len(profiles),
            )
            self.answers[user][version] = answers

    def add_home(self, user: str) -> None:
        home = self.add_with_id("home_profile", user_id=user)
        self.media = {}  # media id -> room id
        for room_type in ("BATHROOM", "BEDROOM"):
            room = self.add_with_id("room", user_id=user, home_id=home, room_type=room_type, state="fresh")
            assessment = self.add_with_id(
                "assessment", user_id=user, room_id=room, status="completed", model_version="stub"
            )
            media = self.add_with_id(
                "media_asset", assessment_id=assessment, storage_path=room_type, retention_until=MARCH
            )
            self.media[media] = room
            self.concern = self.add_with_id(
                "concern",
                user_id=user,
                room_id=room,
                assessment_id=assessment,
                concern_code="TRIP_RUG",
                source="ai",
                status="confirmed",
            )
            self.add_with_id(
                "detection",
                assessment_id=assessment,
                **{"class": "rug"},
                confidence=0.875,
                box=Jsonb([1, 2, 3, 4]),
                concern_id=self.concern,
            )

    def add_run(self, user, status, created_at, concern=False, empty=False) -> None:
        reasons = [{"code": r["code"], "params": {"km": n}} for n, r in enumerate(codes.load("reasons"))]
        random.Random(1).shuffle(reasons)
        # The retired service was active when this result was made.
        shown = [("confirmed", "active", reasons), ("unconfirmed", "retired", [])]
        groups: dict[str, list[dict]] = {"confirmed": [], "unconfirmed": []}
        for group, service, why in [] if empty else shown:
            groups[group].append(
                {
                    "service_id": self.services[service],
                    "service": {"id": self.services[service], "name": {"en": service}},
                    "rank": 1,
                    "display_score": 81,
                    "base_score": 0.7283333333333334,
                    "boost": 0.08,
                    "distance_km": 3.4,
                    "criterion_scores": {"WC-01": 1.0, "WC-04": 0.5},
                    "reasons": why,
                }
            )
        result = {
            **groups,
            "suggested_categories": [{"code": "REHAB", "because": "FALL"}],
            "relaxation_options": [{"type": "DISTANCE", "would_find": 2, "distance_limit_km": 20}],
        }
        version = list(self.answers[user])[-1]
        run = self.add_with_id(
            "recommendation_run",
            user_id=user,
            profile_version_id=version,
            config_version=2,
            algorithm_version="1.0",
            approved_categories=["DAY_CARE", "REHAB"],
            status=status,
            snapshot=Jsonb({"relaxed_distance_km": 20, "concern_codes": [], "result": result}),
            created_at=created_at,
        )
        for group, items in groups.items():
            for i in items:
                self.add(
                    "recommendation_item",
                    run_id=run,
                    service_id=i["service_id"],
                    group=group,
                    rank=i["rank"],
                    base_score=i["base_score"],
                    boost=i["boost"],
                    criterion_scores=Jsonb(i["criterion_scores"]),
                    reasons=Jsonb(i["reasons"]),
                )
                self.items.append((run, i["service_id"], i["criterion_scores"], i["reasons"]))
                del i["criterion_scores"]  # stored, but not part of what the app shows
        if concern:
            self.add("run_concern", run_id=run, concern_id=self.concern)
        self.results[user] = {
            "id": run,
            "status": status,
            "profile_version_id": version,
            "config_version": 2,
            "algorithm_version": "1.0",
            "approved_categories": ["DAY_CARE", "REHAB"],
            "relaxed_distance_km": 20,
            "result": result,
        }


# After the upgrade ----------------------------------------------------------


def check_caregivers(conn: psycopg.Connection, old: OldData) -> None:
    """Reads everything back as the caregiver, with the code the API uses."""
    for user, versions in old.answers.items():
        with conn.transaction():
            claims = json.dumps({"sub": user})
            conn.execute("select set_config('request.jwt.claims', %s, true)", [claims])
            conn.execute("set local role authenticated")
            profiles = PostgresProfiles(conn, user)
            for n, (version, answers) in enumerate(versions.items(), start=1):
                row = profiles.get_version(version)
                assert row and row["version_no"] == n
                assert meaning(row["matching_profile"]) == meaning(answers)
            current = profiles.current_version()
            assert current and current["id"] == list(versions)[-1]
            for purpose in ("general", "home_photo"):
                active = any(c[0] == purpose and c[3] is None for c in old.consents[user])
                assert profiles.has_consent(purpose) == active
            assert PostgresRuns(conn, user).latest() == old.results[user]


def check_rows(conn: psycopg.Connection, old: OldData) -> None:
    def rows(sql: str) -> list[tuple]:
        return [tuple(r.values()) for r in conn.execute(sql).fetchall()]

    consents = rows(
        "select account_id::text, consent_type, policy_version, given_at, withdrawn_at from consent_record"
    )
    names = {"home_photo": "home_media"}
    expected = [(user, names.get(c[0], c[0]), *c[1:]) for user, given in old.consents.items() for c in given]
    assert sorted(consents, key=str) == sorted(expected, key=str)
    assert rows("select distinct preferred_language from caregiver_account") == [("ms",)]

    # Every saved item, also in the older results.
    items = rows(
        """select i.run_id::text, i.service_id::text, i.score_breakdown -> 'criteria',
             coalesce(jsonb_agg(jsonb_build_object('code', x.reason_code, 'params', x.params)
                                order by x.position) filter (where x.id is not null), '[]')
           from recommendation_item i left join item_reason x on x.item_id = i.id group by i.id"""
    )
    assert sorted(items, key=str) == sorted(old.items, key=str)
    assert rows("select count(*) from recommendation_run") == [(5,)]
    assert rows("select concern_id::text from run_concern") == [(old.concern,)]

    media = rows("select id::text, room_id::text from media_upload where assessment_id is not null")
    assert dict(media) == old.media
    assert rows("select count(*) from room where state = 'fresh'") == [(2,)]
    assert rows("select hazard_code, status, count(*) from concern group by 1, 2") == [
        ("TRIP_RUG", "confirmed", 2)
    ]
    assert (
        rows("select object_class, confidence::float, region from detection")
        == [("rug", 0.875, [1, 2, 3, 4])] * 2
    )

    services = rows("select availability, id::text from service")
    assert dict(services) == old.services
    # Postgres may show the yes or no as a boolean or as a word.
    assert rows(
        """select delivery_mode, cost_min::float, cost_max::float, cost_unit, postcode, wheelchair_access,
             subsidy_accepted::text in ('true', 'yes'), last_verified_at
           from service where availability = 'active'"""
    ) == [("home", 100, 250.5, "per_month", "47301", "yes", True, datetime(2026, 1, 30, 16, tzinfo=UTC))]
    for table in ("service_language", "service_schedule", "service_coverage_area", "eligibility_rule"):
        assert rows(f"select count(*) from {table}") == [(3,)]
    assert rows("select count(*) from service_fact") == [(3,)]


def layout(conn: psycopg.Connection) -> dict[str, list]:
    """Everything a migration may change apart from rows."""
    queries = {
        "columns": """select table_name, column_name, data_type, is_nullable, column_default
                      from information_schema.columns where table_schema = 'public'""",
        "constraints": """select conrelid::regclass::text, conname, pg_get_constraintdef(oid)
                          from pg_constraint where connamespace = 'public'::regnamespace""",
        "indexes": "select indexdef from pg_indexes where schemaname = 'public'",
        "policies": """select tablename, policyname, permissive, roles::text, cmd, qual, with_check
                       from pg_policies where schemaname = 'public'""",
        "row security": """select relname, relrowsecurity from pg_class
                           where relnamespace = 'public'::regnamespace and relkind = 'r'""",
        "table rights": """select relname, relacl::text from pg_class
                           where relnamespace = 'public'::regnamespace""",
        "column rights": """select attrelid::regclass::text, attname, attacl::text from pg_attribute
                            where attacl is not null and not attisdropped""",
        "functions": """select p.oid::regprocedure::text, p.prosrc, p.prosecdef, p.proacl::text from pg_proc p
                        where pronamespace = 'public'::regnamespace and not exists (
                          select 1 from pg_depend d where d.objid = p.oid and d.deptype = 'e')""",
        "triggers": """select tgrelid::regclass::text, tgname, pg_get_triggerdef(oid) from pg_trigger
                       where not tgisinternal""",
    }
    return {name: sorted(map(repr, conn.execute(sql).fetchall())) for name, sql in queries.items()}


def test_upgrade_keeps_everything(url, example):
    load_shim(url)
    for f in OLD:
        load(url, f.read_text(encoding="utf-8"))
    with psycopg.connect(url) as conn:
        old = OldData(conn, example)
    # These name columns that 0009 renames, so their second run is before the upgrade.
    for f in filter(safe_to_run_again, OLD):
        load(url, f.read_text(encoding="utf-8"))

    for f in LATER:
        sql = f.read_text(encoding="utf-8")
        if f.name.startswith("0009"):
            refuses_unknown_answers(url, sql, old, example)
        load(url, sql)

    with psycopg.connect(url, autocommit=True, row_factory=dict_row) as conn:
        check_caregivers(conn, old)
        check_rows(conn, old)
        before = layout(conn)
        for f in filter(safe_to_run_again, LATER):
            load(url, f.read_text(encoding="utf-8"))
        assert layout(conn) == before
        check_caregivers(conn, old)
        check_rows(conn, old)


def refuses_unknown_answers(url: str, sql: str, old: OldData, example: dict) -> None:
    """An answer the new layout has no place for stops the upgrade and leaves the old layout as it was."""
    with psycopg.connect(url, autocommit=True) as conn:
        row = conn.execute(
            """insert into profile_version (user_id, version_no, schema_version, matching_profile, is_current)
               values (%s, 999, '1.0', %s, false) returning id""",
            [old.first, Jsonb({**example, "new_question": "YES"})],
        ).fetchone()
        with pytest.raises(psycopg.errors.RaiseException, match="fields would change"):
            load(url, sql)
        # Finds the row only if the old table is still there.
        assert conn.execute("delete from profile_version where id = %s", row).rowcount == 1
