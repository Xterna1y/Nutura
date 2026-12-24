"""Keeps drafts and their evidence in the database. Needs psycopg, so use the Python in api/.venv.

A draft has availability = 'draft', which the app lists only as a place to call, once it has a description.
Only approve() makes it a match.
"""

import json
import uuid
from collections.abc import Callable, Iterable
from datetime import date
from pathlib import Path
from typing import Any

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row

from recheck import extract, fetch
from recheck.discover import REGISTERS, Lead, postcode
from recheck.fetch import Page

Row = dict[str, Any]
Read = Callable[[Iterable[str]], dict[str, Page]]

CODES = Path(__file__).resolve().parents[1] / "contracts" / "codes"
FLAGS = (
    "step_free",
    "transport",
    "nursing_care",
    "dementia_trained",
    "secure_environment",
    "personal_care",
)
UNITS = {"per_month", "per_day", "per_session", "per_item", "free", "unknown"}
OUTCOMES = {"supported", "conflict", "not_stated"}
# Everything a review may set. All but the names need a fact with a quote.
TEXT = {"name_en", "name_ms", "description_en"}
CONTACT = {"website", "phone", "whatsapp"}
LISTS = {"also_provides", "stages_served", "languages", "schedule"}
COST = {"cost_min", "cost_max", "cost_unit"}
SETTABLE = TEXT | CONTACT | LISTS | COST | {"category_code", *FLAGS}
# Review files use the API's field names. The database's name where it differs (Figure 4.4).
COLUMN = {"step_free": "wheelchair_access"}


def connect(url: str, live: bool = False) -> psycopg.Connection[Row]:
    """Refuses any database that is not on this computer unless live is set."""
    host = str(conninfo_to_dict(url).get("host") or "")
    if host not in ("localhost", "127.0.0.1", "::1") and not live:
        raise ValueError("this is not a local database. Add --live if you really mean to change it")
    return psycopg.connect(url, row_factory=dict_row, prepare_threshold=None)


def _fact(conn: Any, service_id: str, field: str, outcome: str, by: str, **more: str) -> None:
    conn.execute(
        """insert into service_fact (service_id, field, outcome, checked_by, value, source_url, quote)
           values (%s, %s, %s, %s, %s, %s, %s)
           on conflict (service_id, field, source_url, checked_by) do update set
             outcome = excluded.outcome, value = excluded.value,
             quote = excluded.quote, checked_at = now()""",
        [service_id, field, outcome, by] + [more.get(k, "") for k in ("value", "source_url", "quote")],
    )


# Step 1: registers to drafts --------------------------------------------------


def add_drafts(conn: Any, found: list[Lead]) -> int:
    """Adds each new lead once. A place that is already there is left exactly as it is."""
    added = 0
    for x in found:
        key = str(uuid.uuid5(uuid.NAMESPACE_URL, "nutura-lead:" + x.id))
        code = postcode(x.address)
        conn.execute(
            "insert into provider (id, name, phone) values (%s, %s, %s) on conflict (id) do nothing",
            [key, x.name, f"+{x.phone}" if x.phone.startswith("60") else x.phone or None],
        )
        new = conn.execute(
            """insert into service (id, provider_id, category_code, name_en, name_ms, address, area_name,
                                    postcode, location, availability, source_type, source_url)
               select %s, %s, %s, %s, %s, %s, coalesce(p.area_name, ''), p.postcode,
                      coalesce(p.centroid, 'POINT EMPTY'::geography), 'draft', 'official_register', %s
               from (select 1) one left join postcode_area p on p.postcode = %s
               on conflict (id) do nothing""",
            [
                *(key, key, "DAY_CARE" if x.kind == "day" else "NURSING_HOME", x.name, x.name),
                *(x.address, REGISTERS[x.register], code),
            ],
        ).rowcount
        if new:
            added += 1
            says = f"{x.name}, {x.address}, {x.kind}"
            _fact(*(conn, key, "register", "found", "engine"), value=says, source_url=REGISTERS[x.register])
            for name, value in (("list", x.register), ("why_first", x.why_first), ("note", x.note)):
                if value:
                    _fact(conn, key, name, "found", "engine", value=value)
    return added


# Step 2: websites to facts ----------------------------------------------------


def collect(conn: Any, ids: list[str] | None = None, read: Read = fetch.fetch_all) -> list[str]:
    """Reads each known website and saves what it says. Returns one line per place."""
    rows = conn.execute(
        """select s.id::text, s.name_en, s.provider_id, p.website, p.phone, p.whatsapp, p.social_links
           from service s join provider p on p.id = s.provider_id
           where not s.is_demo and s.availability <> 'retired' and p.website is not null
             and (%s::uuid[] is null or s.id = any(%s::uuid[])) order by s.name_en""",
        [ids, ids],
    ).fetchall()
    conn.commit()  # do not hold the database while reading websites
    homes = read(r["website"] for r in rows)
    more = {u: extract.useful_pages(p.html, u) for u, p in homes.items() if p.outcome == "ok"}
    pages = homes | read(x for links in more.values() for x in links)
    out = []
    for r in rows:
        home = homes[r["website"]]
        if home.outcome != "ok":
            out.append(f"{r['name_en']}: {home.outcome.replace('_', ' ')}, {home.detail}")
            continue
        with conn.transaction():
            now = conn.execute(
                """select p.website, p.phone, p.whatsapp
                   from service s join provider p on p.id = s.provider_id
                   where s.id = %s and s.availability <> 'retired' for update""",
                [r["id"]],
            ).fetchone()
            if now is None or any(now[k] != r[k] for k in now):
                out.append(f"{r['name_en']}: not saved, it changed while its website was being read")
                continue
            conn.execute(
                """delete from service_fact where service_id = %s and checked_by = 'engine'
                   and field not in ('register', 'list', 'why_first', 'note')""",
                [r["id"]],
            )
            numbers: set[str] = set()
            links: dict[str, set[str]] = {}
            saved: set[tuple[str, str]] = set()  # headers and footers repeat on every page
            for url in (r["website"], *more[r["website"]]):
                if pages[url].outcome != "ok":
                    continue
                facts = extract.facts(pages[url].html)
                numbers |= {*facts["phones"], *facts["whatsapp"]}
                for name in ("phones", "whatsapp", "postcodes", "prices", "hours", "closed", "paused"):
                    value = facts[name]
                    text = value if isinstance(value, str) else ", ".join(f"{v}" for v in value or ())
                    if text and (name, text) not in saved:
                        saved.add((name, text))
                        _fact(conn, r["id"], name, "found", "engine", value=text, source_url=url)
                for site, found in extract.social(pages[url].html).items():
                    fresh = [x for x in found if x not in links.get(site, set())]
                    links.setdefault(site, set()).update(found)
                    if not fresh:
                        continue
                    _fact(conn, r["id"], site, "found", "engine", value=", ".join(fresh), source_url=url)
            ours = {extract.phone(r[k] or "") for k in ("phone", "whatsapp")} - {None}
            if ours:
                shown = ", ".join(sorted(numbers)) or "none"
                outcome = "supported" if ours & numbers else "conflict" if numbers else "not_stated"
                _fact(
                    *(conn, r["id"], "listed_phone", outcome, "engine"),
                    value=f"listed {r['phone'] or r['whatsapp']}, the site has {shown}",
                    source_url=r["website"],
                )
            # Two different pages for one site means we cannot tell which is theirs.
            only = {k: next(iter(v)) for k, v in links.items() if len(v) == 1}
            conn.execute(
                "update provider set social_links = %s::jsonb || social_links where id = %s",
                [json.dumps(only), r["provider_id"]],
            )
        out.append(f"{r['name_en']}: {len(numbers)} numbers, social: {', '.join(links) or 'none'}")
    return out


# Step 3: the assistant's part --------------------------------------------------------


def todo(conn: Any, need: str, limit: int) -> list[Row]:
    """Places waiting for a website search or a description, best leads first, with all their facts."""
    waiting = {
        "website": """p.website is null and s.availability = 'draft'
                      and not exists (select 1 from service_fact w
                      where w.service_id = s.id and w.field = 'website' and w.checked_by = 'assistant')""",
        "description": """s.description_en = '' and s.availability in ('draft', 'active')
                          and coalesce(p.phone, p.whatsapp, p.website) is not null
                          and (p.website is not null or exists (select 1 from service_fact w
                          where w.service_id = s.id and w.field = 'website'
                            and w.checked_by = 'assistant'))""",
    }[need]
    return conn.execute(
        f"""select s.id::text, s.name_en, s.address, s.category_code, s.availability as status,
                   p.phone, p.whatsapp,
                   p.website, p.social_links,
                   (select jsonb_agg(jsonb_build_object('field', f.field, 'value', f.value, 'outcome',
                      f.outcome, 'source_url', f.source_url, 'quote', f.quote, 'checked_by', f.checked_by)
                      order by f.field, f.source_url) from service_fact f where f.service_id = s.id) as facts
            from service s join provider p on p.id = s.provider_id
            where not s.is_demo and {waiting}
            order by exists (select 1 from service_fact f where f.service_id = s.id
                             and f.field = 'why_first') desc,
                     (select case f.value when 'MOH nursing home' then 0 when 'JKM elderly' then 1 else 2 end
                      from service_fact f where f.service_id = s.id and f.field = 'list'),
                     s.name_en
            limit %s""",
        [limit],
    ).fetchall()


def _plain(text: str) -> str:
    return " ".join(text.split()).casefold()


def _allowed_codes() -> dict[str, set[str]]:
    questions = json.loads((CODES / "options.json").read_text(encoding="utf-8"))["questions"]
    options = {q["field"]: {o["code"] for o in q["options"]} for q in questions}
    categories = {c["code"] for c in json.loads((CODES / "categories.json").read_text(encoding="utf-8"))}
    return {
        "category_code": categories,
        "also_provides": categories,
        "stages_served": options["stage"] - {"NOT_SURE"},
        "languages": options["languages"] - {"ANY"},
        "schedule": options["schedule_slots"] - {"FLEXIBLE"},
    }


def _bad_value(name: str, value: Any, codes: dict[str, set[str]]) -> str | None:
    ok: Any
    if name in LISTS:
        ok = isinstance(value, list) and value and set(value) <= codes[name]
    elif name == "category_code":
        ok = value in codes[name]
    elif name in FLAGS:
        ok = value in ("yes", "no")
    elif name == "cost_unit":
        ok = value in UNITS
    elif name in COST:
        ok = isinstance(value, int | float) and value >= 0
    elif name == "website":
        ok = isinstance(value, str) and value.startswith(("http://", "https://"))
        ok = ok and not extract.social_page(value)
    elif name in CONTACT:
        ok = isinstance(value, str) and extract.phone(value)
    elif name == "description_en":
        ok = isinstance(value, str) and 40 <= len(value) <= 400 and "\u2014" not in value
    else:
        ok = isinstance(value, str) and value.strip()
    return None if ok else f"{name}: {value!r} is not allowed"


def _check_item(item: Row, row: Row | None, pages: dict[str, Page], codes: dict[str, set[str]]) -> list[str]:
    """Problems with one review. Also marks each fact it could not check itself."""
    if row is None:
        return ["no such place, or it is demo data or retired"]
    if unknown := item.keys() - SETTABLE - {"id", "facts", "social_links", "reject"}:
        return [f"unknown fields: {', '.join(sorted(unknown))}"]
    problems = []
    for f in item.get("facts", []):
        name, url, quote = f.get("field", ""), f.get("source_url", ""), f.get("quote", "")
        if f.get("outcome") not in OUTCOMES or not name:
            problems.append(f"{name or 'a fact'}: outcome must be one of {', '.join(sorted(OUTCOMES))}")
        elif f["outcome"] == "not_stated":
            continue
        elif len(quote) < 6 or not url:
            problems.append(f"{name}: needs a source_url and a quote")
        elif url == row["source_url"] and row["register"]:
            if _plain(quote) not in _plain(row["register"]):
                problems.append(f"{name}: the quote is not in the register entry")
        elif pages[url].outcome != "ok":
            f["outcome"] = "unchecked"
        elif _plain(quote) not in _plain(extract.visible_text(pages[url].html)):
            problems.append(f"{name}: the quote is not on {url}")
    proven = {f.get("field") for f in item.get("facts", []) if f.get("outcome") == "supported"}
    for name in item.keys() & SETTABLE:
        if bad := _bad_value(name, item[name], codes):
            problems.append(bad)
        if name not in ("name_en", "name_ms") and name not in proven:
            problems.append(f"{name}: no supported fact with a quote the engine could check")
        if row["status"] != "draft" and name != "description_en":
            problems.append(f"{name}: only a draft can change this")
    if row["description_en"] and row["status"] != "draft" and "description_en" in item:
        problems.append("description_en: already written")
    if item.get("reject") and row["status"] != "draft":
        problems.append("reject: only for drafts")
    for site, url in item.get("social_links", {}).items():
        found = extract.social_page(url)
        if not found or found[0] != site:
            problems.append(f"{site}: {url} is not a {site} page")
    return problems


def _apply(conn: Any, item: Row, row: Row) -> None:
    key = item["id"]
    for f in item.get("facts", []):
        _fact(
            *(conn, key, f["field"], f["outcome"], "assistant"),
            **{k: str(f.get(k, "")) for k in ("value", "source_url", "quote")},
        )
    if item.get("reject"):
        _fact(conn, key, "rejected", "found", "assistant", value=item["reject"])
        conn.execute("update service set availability = 'retired' where id = %s", [key])
        return
    for name in item.keys() & (TEXT | {"category_code", "also_provides", "stages_served", *FLAGS}):
        conn.execute(f"update service set {COLUMN.get(name, name)} = %s where id = %s", [item[name], key])
    for name in item.keys() & CONTACT:
        conn.execute(f"update provider set {name} = %s where id = %s", [item[name], row["provider_id"]])
    for name, table, column in (
        ("languages", "service_language", "language_code"),
        ("schedule", "service_schedule", "slot_code"),
    ):
        if name in item:
            conn.execute(f"delete from {table} where service_id = %s", [key])
            for code in set(item[name]):
                conn.execute(f"insert into {table} (service_id, {column}) values (%s, %s)", [key, code])
    if item.keys() & COST:
        conn.execute(
            "update service set cost_min = %s, cost_max = %s, cost_unit = %s where id = %s",
            [item.get("cost_min"), item.get("cost_max"), item.get("cost_unit", "unknown"), key],
        )
    tidy = {}
    for site, url in item.get("social_links", {}).items():
        found = extract.social_page(url)
        assert found is not None  # _check_item refused the rest
        tidy[site] = found[1]
        on_site = row["social_links"].get(site) == found[1]
        # Social sites ask not to be read by scripts, so a person has to open these.
        _fact(conn, key, site, "supported" if on_site else "unchecked", "assistant", value=found[1])
    if tidy:
        conn.execute(
            "update provider set social_links = social_links || %s::jsonb where id = %s",
            [json.dumps(tidy), row["provider_id"]],
        )


_REVIEWED = """select s.id::text, s.name_en, s.availability as status, s.description_en, s.source_url,
                      s.provider_id,
                      p.social_links, (select f.value from service_fact f where f.service_id = s.id
                       and f.field = 'register' and f.checked_by = 'engine' limit 1) as register
               from service s join provider p on p.id = s.provider_id
               where s.id = any(%s::uuid[]) and not s.is_demo and s.availability <> 'retired'"""


def review(conn: Any, items: list[Row], read: Read = fetch.fetch_all) -> list[str]:
    """Saves the assistant's findings, one place at a time. A place with any problem is not saved at all."""
    before = {r["id"]: r for r in conn.execute(_REVIEWED, [[x["id"] for x in items]]).fetchall()}
    conn.commit()  # do not hold the database while reading websites
    registers = set(REGISTERS.values())
    urls = {f.get("source_url", "") for x in items for f in x.get("facts", [])} - {""} - registers
    pages = read(sorted(urls)) | {u: Page(u, "not_checked", "a register") for u in registers}
    codes, out = _allowed_codes(), []
    for item in items:
        old = before.get(item["id"])
        with conn.transaction():
            # Look again and lock it, because a person may have approved it in the meantime.
            row = conn.execute(_REVIEWED + " for update", [[item["id"]]]).fetchone()
            problems = _check_item(item, row, pages, codes)
            if old and row and old["status"] != row["status"]:
                problems.append(f"it went from {old['status']} to {row['status']} during this review")
            if not problems and row:
                _apply(conn, item, row)
        name = row["name_en"] if row else old["name_en"] if old else item["id"]
        if problems:
            out.append(f"NOT SAVED {name}: " + "; ".join(problems))
        else:
            out.append(f"saved {name}" + (" as not relevant" if item.get("reject") else ""))
    return out


# Step 4: the person's part ----------------------------------------------------


def ready(conn: Any) -> list[Row]:
    """Drafts with a description, and anything about them that needs a look."""
    return conn.execute(
        """select s.id::text, s.name_en, s.category_code, s.address, s.description_en, p.phone, p.website,
                  p.social_links, coalesce((select jsonb_agg(jsonb_build_object('field', f.field, 'outcome',
                    f.outcome, 'value', f.value) order by f.field) from service_fact f
                    where f.service_id = s.id
                      and (f.outcome in ('conflict', 'unchecked') or f.field in ('note', 'paused', 'closed'))
                  ), '[]') as look
           from service s join provider p on p.id = s.provider_id
           where s.availability = 'draft' and s.description_en <> '' order by s.name_en"""
    ).fetchall()


def approve(conn: Any, ids: list[str], today: date, delivery: str | None = None) -> list[str]:
    """Shows these drafts in the app as verified today. Only for a person to run.

    delivery says whether they are a centre, come to the home, or both, if the drafts do not say yet."""
    done = conn.execute(
        """update service set availability = 'active', verification_status = 'verified',
             delivery_mode = coalesce(%s, delivery_mode),
             last_verified_at = %s::timestamp at time zone 'Asia/Kuala_Lumpur', updated_at = now()
           where id = any(%s::uuid[]) and availability = 'draft' and description_en <> ''
             and coalesce(%s, delivery_mode) <> 'unknown'
             and exists (select 1 from provider p where p.id = provider_id
                         and coalesce(p.phone, p.whatsapp, p.website) is not null)
             and not st_isempty(location::geometry)
           returning id::text, name_en""",
        [delivery, today, ids, delivery],
    ).fetchall()
    for r in done:
        _fact(conn, r["id"], "approved", "found", "person", value=today.isoformat())
    missed = set(ids) - {r["id"] for r in done}
    return [f"approved {r['name_en']}" for r in done] + [
        f"NOT APPROVED {x}: it must be a draft with a description, a contact, a known postcode "
        "and a delivery mode (--delivery centre, home or both)"
        for x in sorted(missed)
    ]
