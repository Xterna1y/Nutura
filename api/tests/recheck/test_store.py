"""Drafts in a real database. Skipped unless TEST_DATABASE_URL is set, like tests/api/test_postgres.py."""

import os
from datetime import date

import pytest
from recheck import places, store
from recheck.discover import REGISTERS, Lead
from recheck.fetch import Page

URL = os.environ.get("TEST_DATABASE_URL", "")
needs_database = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")
SITE = "https://home.example/"
HOME = """<p>Rawang Test Home, 9 Jalan Ujian. Call 03-9221 5155. Nurses on duty all day.</p>
<a href="/contact">Contact</a><a href="https://www.facebook.com/rawangtest">f</a>"""
PAGES = {
    SITE: Page(SITE, "ok", html=HOME),
    SITE + "contact": Page(SITE + "contact", "ok", html=HOME + "RM 1,800 a month"),
}


def read(urls):
    return {u: PAGES.get(u, Page(u, "not_checked", "robots.txt disallows it")) for u in urls}


def lead(name="RAWANG TEST HOME", **more):
    values = {"address": "9 JALAN UJIAN, 48000, Selangor", "phone": "60392215155", "kind": "day"}
    values |= {
        "why_first": "day centre",
        "register": "JKM elderly",
        "note": "",
        "first_seen": "",
        "new": True,
    }
    return Lead(name=name, **(values | more))


@pytest.fixture
def conn():
    connection = store.connect(URL)
    yield connection
    connection.rollback()
    connection.execute("delete from service where name_en ilike '%test home%'")
    connection.execute(
        "delete from provider p where not exists (select 1 from service where provider_id = p.id)"
    )
    connection.commit()
    connection.close()


@pytest.fixture
def draft(conn):
    assert store.add_drafts(conn, [lead()]) == 1
    conn.commit()
    return conn.execute("select id::text from service where name_en = 'RAWANG TEST HOME'").fetchone()["id"]


def fact(field, quote, url=SITE, outcome="supported"):
    return {"field": field, "outcome": outcome, "source_url": url, "quote": quote}


def one(conn, draft):
    sql = (
        "select s.*, p.website, p.phone, p.social_links from service s join provider p on p.id = provider_id"
    )
    return conn.execute(sql + " where s.id = %s", [draft]).fetchone()


def test_a_remote_database_needs_live():
    with pytest.raises(ValueError, match="not a local database"):
        store.connect("postgresql://u:p@db.example.com/postgres")


@needs_database
def test_drafts_are_added_once_and_hidden_from_the_app(conn, draft):
    assert store.add_drafts(conn, [lead()]) == 0
    row = one(conn, draft)
    assert (row["availability"], row["category_code"], row["phone"]) == ("draft", "DAY_CARE", "+60392215155")
    assert row["address"] and row["area_name"]
    conn.commit()
    with conn.transaction(force_rollback=True):
        conn.execute("set local role authenticated")
        assert conn.execute("select 1 from service where id = %s", [draft]).fetchone() is None
        with pytest.raises(store.psycopg.errors.InsufficientPrivilege):
            conn.execute("select 1 from service_fact")


@needs_database
def test_whole_path_from_draft_to_approved(conn, draft):
    assert [r["id"] for r in store.todo(conn, "website", 500) if r["id"] == draft]
    found = {"id": draft, "website": SITE, "facts": [fact("website", "9 Jalan Ujian")]}
    assert store.review(conn, [found], read) == ["saved RAWANG TEST HOME"]
    store.collect(conn, [draft], read)
    row = one(conn, draft)
    assert row["social_links"] == {"facebook": "https://www.facebook.com/rawangtest"}
    job = next(r for r in store.todo(conn, "description", 500) if r["id"] == draft)
    outcomes = {f["field"]: f["outcome"] for f in job["facts"]}
    assert outcomes["listed_phone"] == "supported" and outcomes["prices"] == "found"
    assert sum(f["field"] == "facebook" for f in job["facts"]) == 1
    assert "NOT APPROVED" in store.approve(conn, [draft], date(2026, 12, 24))[0]
    text = "Day centre in Rawang for older people, with nurses on duty."
    written = {"id": draft, "description_en": text, "nursing_care": "yes", "schedule": ["WEEKDAY_DAY"]}
    written["facts"] = [fact(x, "nurses on  duty") for x in ("description_en", "nursing_care", "schedule")]
    assert store.review(conn, [written], read) == ["saved RAWANG TEST HOME"]
    assert [r["id"] for r in store.ready(conn)].count(draft) == 1
    assert store.approve(conn, [draft], date(2026, 12, 24)) == ["approved RAWANG TEST HOME"]
    row = one(conn, draft)
    assert (row["availability"], row["verification_status"], row["nursing_care"]) == (
        "active",
        "verified",
        "yes",
    )
    again = store.review(conn, [{"id": draft, "nursing_care": "no", "facts": []}], read)
    assert "only a draft can change this" in again[0]


@needs_database
@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"nursing_care": "yes", "facts": [fact("nursing_care", "dementia nurses")]}, "quote is not on"),
        ({"nursing_care": "yes"}, "no supported fact"),
        (
            {"nursing_care": "yes", "facts": [fact("nursing_care", "nurses", "https://x.example")]},
            "no supported",
        ),
        ({"category_code": "SPA", "facts": [fact("category_code", "Rawang Test")]}, "not allowed"),
        ({"website": "https://facebook.com/x", "facts": [fact("website", "Rawang Test")]}, "not allowed"),
        ({"verification_status": "verified"}, "unknown fields"),
        ({"social_links": {"facebook": "https://x.example"}}, "not a facebook page"),
    ],
)
def test_claims_without_proof_are_refused(conn, draft, change, problem):
    before = one(conn, draft)
    result = store.review(conn, [{"id": draft, **change}], read)
    assert result[0].startswith("NOT SAVED") and problem in result[0]
    assert one(conn, draft) == before


@needs_database
def test_register_quotes_social_pages_and_rejects(conn, draft):
    text = "Day centre in Rawang on the JKM register. Call to ask what it offers."
    item = {"id": draft, "description_en": text, "social_links": {"facebook": "https://fb.com/rawangtest"}}
    item["facts"] = [fact("description_en", "9 jalan ujian", REGISTERS["JKM elderly"])]
    assert store.review(conn, [item], read) == ["saved RAWANG TEST HOME"]
    look = next(r for r in store.ready(conn) if r["id"] == draft)["look"]
    assert [(x["field"], x["outcome"]) for x in look] == [("facebook", "unchecked")]
    assert "not relevant" in store.review(conn, [{"id": draft, "reject": "duplicate"}], read)[0]
    assert one(conn, draft)["availability"] == "retired"
    assert store.add_drafts(conn, [lead()]) == 0  # it does not come back


@needs_database
def test_a_changed_phone_is_a_conflict(conn):
    store.add_drafts(conn, [lead("OTHER TEST HOME", phone="60312345678")])
    key = conn.execute("select id::text from service where name_en = 'OTHER TEST HOME'").fetchone()["id"]
    conn.execute("update provider set website = %s where id = %s", [SITE, key])
    store.collect(conn, [key], read)
    sql = "select outcome from service_fact where service_id = %s and field = 'listed_phone'"
    assert conn.execute(sql, [key]).fetchone()["outcome"] == "conflict"


@needs_database
def test_google_places_are_matched_once(conn, draft):
    conn.execute(
        "update service set description_en = 'A home.', address = '1 Jalan Ria, 48000 Rawang' where id = %s",
        [draft],
    )
    asked = []

    def search(text):
        asked.append(text)
        return [
            {
                "id": "g1",
                "displayName": {"text": "Rawang Test"},
                "formattedAddress": "1, Jalan Ria, 48000 Rawang",
            }
        ]

    assert any("matched: RAWANG TEST HOME" in x for x in places.match(conn, search))
    before = len(asked)
    places.match(conn, search)
    assert not any("RAWANG TEST HOME" in x for x in asked[before:])
    assert (
        conn.execute("select google_place_id g from service where id = %s", [draft]).fetchone()["g"] == "g1"
    )
