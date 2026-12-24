"""Turns fetched pages into a dated snapshot, then compares snapshots, sources and the service list."""

import csv
import json
import re
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from pathlib import Path
from typing import Any

from recheck import extract, jkm, status
from recheck.fetch import Page

SOURCES = Path(__file__).with_name("sources.csv")
CHECKED_FIELDS = ("phone", "whatsapp", "postcode", "cost_min", "cost_max")
CHANGE_COLUMNS = ("accept", "key", "field", "old", "new", "reason", "source", "found_on")
BRANCHES = ("", "same", "other", "unclear")
COVERS = ("", "service", "group", "business")

Snapshot = dict[str, Any]


@dataclass(frozen=True)
class Source:
    """Where to look for one service. own_pages describe this service, group_pages the whole company."""

    key: str
    own_pages: tuple[str, ...]
    group_pages: tuple[str, ...]
    facebook: str = ""
    fb_phone: str = ""
    fb_branch: str = ""
    sign_date: date | None = None
    sign_source: str = ""
    sign_covers: str = ""
    jkm_name: str = ""
    jkm_branch: str = ""

    @property
    def pages(self) -> tuple[str, ...]:
        return self.own_pages + self.group_pages


@dataclass
class Result:
    key: str
    name: str
    service: tuple[str, str]
    business: tuple[str, str]
    changes: list[dict[str, str]] = field(default_factory=list)
    look: list[str] = field(default_factory=list)
    agrees: list[tuple[str, str]] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    unread: list[str] = field(default_factory=list)


def load_services(path: Path) -> dict[str, dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as f:
        return {r["key"]: r for r in csv.DictReader(f)}


def load_sources(path: Path = SOURCES) -> dict[str, Source]:
    out = {}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["fb_branch"] not in BRANCHES or r["jkm_branch"] not in BRANCHES:
                raise ValueError(f"{r['key']}: branch must be same, other or unclear")
            if r["sign_covers"] not in COVERS or bool(r["sign_date"]) != bool(r["sign_covers"]):
                raise ValueError(f"{r['key']}: a sign date needs sign_covers: service, group or business")
            own, group = (tuple(u for u in r[k].split("|") if u) for k in ("own_pages", "group_pages"))
            if not own:
                raise ValueError(f"{r['key']}: needs at least one own page")
            out[r["key"]] = Source(
                key=r["key"],
                own_pages=own,
                group_pages=group,
                facebook=r["facebook"],
                fb_phone=r["fb_phone"],
                fb_branch=r["fb_branch"],
                sign_date=date.fromisoformat(r["sign_date"]) if r["sign_date"] else None,
                sign_source=r["sign_source"],
                sign_covers=r["sign_covers"],
                jkm_name=r["jkm_name"],
                jkm_branch=r["jkm_branch"],
            )
    return out


# Snapshots ------------------------------------------------------------------


def _shows(service: dict[str, str], text: str, facts: dict[str, Any]) -> bool:
    """Does this page still look like this provider's page?"""
    numbers = {_number(service["phone"]), _number(service["whatsapp"])} - {""}
    if numbers & {*facts["phones"], *facts["whatsapp"]}:
        return True
    names = [re.sub(r"\(.*?\)", "", service[k]).strip().casefold() for k in ("provider", "name_en")]
    return any(n and n in text.casefold() for n in names)


def snapshot(
    services: dict[str, dict[str, str]],
    sources: dict[str, Source],
    pages: dict[str, Page],
    register: list[dict[str, str | None]] | None,
    checked_at: datetime,
) -> Snapshot:
    """Facts only. Page text is not kept, because it can name staff and patients."""
    out: Snapshot = {
        "checked_at": checked_at.isoformat(timespec="seconds"),
        "rules": extract.RULES_VERSION,
        "pages": {},
        "register": None,
    }
    for url, page in pages.items():
        entry: dict[str, Any] = {"outcome": page.outcome, "detail": page.detail}
        if page.outcome == "ok":
            entry["facts"] = extract.facts(page.html)
            text = extract.visible_text(page.html)
            users = [k for k, s in sources.items() if url in s.pages]
            entry["shows"] = [k for k in users if _shows(services[k], text, entry["facts"])]
        out["pages"][url] = entry
    if register is not None:
        out["register"] = {
            k: jkm.find(register, s.jkm_name, services[k]["postcode"])
            for k, s in sources.items()
            if s.jkm_name
        }
    return out


def save(snap: Snapshot, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (re.sub(r"[^\dT]", "", snap["checked_at"][:19]) + ".json")
    with open(path, "x", encoding="utf-8") as f:
        json.dump(snap, f, indent=1, sort_keys=True)
    return path


def load_history(folder: Path) -> list[Snapshot]:
    snaps = [json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("*.json")]
    return sorted(snaps, key=lambda s: s["checked_at"])


# Comparing ------------------------------------------------------------------


def _number(text: str) -> str:
    return extract.phone(text) or extract.digits(text)


def _day(snap: Snapshot) -> date:
    return datetime.fromisoformat(snap["checked_at"]).date()


def _outcome(snap: Snapshot, urls: tuple[str, ...]) -> str | None:
    """One word for a group of pages. None if this snapshot did not look at them."""
    seen = {snap["pages"][u]["outcome"] for u in urls if u in snap["pages"]}
    if not seen:
        return None
    if "ok" in seen:
        return "ok"
    return "failed" if seen & {"failed", "gone"} else "not_checked"


def _history(snaps: list[Snapshot], urls: tuple[str, ...]) -> list[tuple[date, str]]:
    return [(_day(s), o) for s in snaps if (o := _outcome(s, urls))]


def _values(snap: Snapshot, urls: tuple[str, ...], name: str) -> set[Any]:
    """Every value of one service field found on these pages."""
    kinds = {
        "phone": ("phones", "whatsapp"),
        "whatsapp": ("whatsapp", "phones"),
        "postcode": ("postcodes",),
        "cost_min": ("prices",),
        "cost_max": ("prices",),
        "hours": ("hours",),
    }[name]
    facts = [snap["pages"][u].get("facts") for u in urls if u in snap["pages"]]
    return {v for f in facts if f for kind in kinds for v in f[kind]}


def _wanted(service: dict[str, str], name: str) -> Any:
    text = service[name]
    if not text:
        return None
    if name in ("phone", "whatsapp"):
        return _number(text)
    return text if name == "postcode" else float(text)


def _written(name: str, value: Any) -> str:
    """The way services_real.csv writes it."""
    if name == "phone":
        return f"+{value}" if value.startswith("60") else value
    return f"{value:g}" if isinstance(value, float) else str(value)


def _all_read(snap: Snapshot, urls: tuple[str, ...]) -> bool:
    return all(snap["pages"].get(u, {}).get("outcome") == "ok" for u in urls)


def _check_field(service: dict[str, str], s: Source, snaps: list[Snapshot], name: str, r: Result) -> None:
    now, wanted = snaps[-1], _wanted(service, name)
    if wanted is None:
        return
    if wanted in _values(now, s.pages, name):
        r.agrees.append(("own site", name))
        return
    if not _all_read(now, s.pages):
        r.unread.append(name)
        return
    before = next((x for x in reversed(snaps[:-1]) if wanted in _values(x, s.pages, name)), None)
    if before is None:
        r.look.append(f"{name} {service[name]} is not on the pages checked, and never was in a snapshot")
        return
    known = _values(before, s.pages, name)
    fresh = sorted(_values(now, s.own_pages, name) - known)
    elsewhere = sorted(_values(now, s.group_pages, name) - known - set(fresh))
    reason = f"was on the page on {_day(before)}, now gone"
    if len(fresh) > 1:
        reason += "; several new values: " + ", ".join(_written(name, v) for v in fresh)
    if elsewhere:
        reason += "; branch unclear: " + ", ".join(_written(name, v) for v in elsewhere)
    kind = [u for u in s.own_pages if fresh and fresh[0] in _values(now, (u,), name)]
    r.changes.append(
        {
            "accept": "",
            "key": s.key,
            "field": name,
            "old": service[name],
            "new": _written(name, fresh[0]) if len(fresh) == 1 else "",
            "reason": reason,
            "source": (kind or list(s.own_pages))[0],
            "found_on": str(_day(now)),
        }
    )


def _check_other_source(service: dict[str, str], label: str, number: str, branch: str, r: Result) -> None:
    ours = {_number(service["phone"]), _number(service["whatsapp"])} - {""}
    if not ours or not number:
        return
    shown = _written("phone", _number(number))
    if _number(number) in ours:
        r.agrees.append((label, "phone"))
    elif branch == "same":
        r.look.append(
            f"phone conflict: {label} has {shown}, the list has {service['phone']}. Neither is dated"
        )
    elif branch == "unclear":
        r.look.append(f"branch unclear: {label} has {shown}, so this may not be a conflict")


def _check_register(service: dict[str, str], s: Source, snaps: list[Snapshot], r: Result) -> None:
    reads = [x["register"][s.key] for x in snaps if x["register"] and s.key in x["register"]]
    now = snaps[-1]["register"]
    if not s.jkm_name or not now or s.key not in now:
        return
    if now[s.key]:
        r.agrees.append(("JKM register", "listing"))
        _check_other_source(service, "JKM register", now[s.key]["phone"] or "", s.jkm_branch, r)
    elif any(reads[:-1]):
        r.look.append("was on the JKM register before and is not there now")
    else:
        r.look.append("not found on the JKM register under the expected name, which proves nothing by itself")


def _check_wording(s: Source, snaps: list[Snapshot], r: Result) -> None:
    now = snaps[-1]
    for url in s.own_pages:
        page = now["pages"].get(url, {})
        older = next((x for x in reversed(snaps[:-1]) if "facts" in x["pages"].get(url, {})), None)
        if "facts" not in page or not older or older["rules"] != now["rules"]:
            continue
        a, b = older["pages"][url]["facts"], page["facts"]
        if a["hours"] != b["hours"]:
            gone, new = sorted(set(a["hours"]) - set(b["hours"])), sorted(set(b["hours"]) - set(a["hours"]))
            r.look.append(f"hours changed on {url}: gone {gone or 'none'}, new {new or 'none'}")
        elif a["text_hash"] != b["text_hash"] and not r.changes:
            r.look.append(f"wording changed on {url}, but no rule caught a fact")


def _judge(s: Source, snaps: list[Snapshot], today: date) -> tuple[tuple[str, str], tuple[str, str]]:
    now = snaps[-1]
    read = [now["pages"][u] for u in s.own_pages if "facts" in now["pages"].get(u, {})]
    sign = s.sign_date
    if sign and sign > today:
        raise ValueError(f"{s.key}: sign_date {sign} is in the future")
    earlier = [x["pages"].get(u, {}) for x in snaps[:-1] for u in s.own_pages]
    shown_before = any(s.key in p.get("shows", []) for p in earlier)
    shown_now = len(read) < len(s.own_pages) or any(s.key in p["shows"] for p in read)
    business = status.Evidence(_history(snaps, s.pages), sign)
    own = replace(
        business,
        history=_history(snaps, s.own_pages),
        last_sign=None if s.sign_covers == "business" else sign,
        closed=next((p["facts"]["closed"] for p in read if p["facts"]["closed"]), None),
        paused=next((p["facts"]["paused"] for p in read if p["facts"]["paused"]), None),
        identity_lost=shown_before and not shown_now,
    )
    label, why = status.decide(own, today)
    whole = status.decide(business, today)
    if label == status.LIKELY_CLOSED and not own.closed and whole[0] != status.LIKELY_CLOSED:
        label, why = status.UNSURE, why.split(" and no other")[0] + ", but the company's other pages work"
    if s.sign_covers == "business" and why == "no dated sign of activity":
        why = "the dated sign is for the organisation, not this service"
    if s.sign_covers == "group" and label in (status.ACTIVE, status.LIKELY_ACTIVE):
        why += ", for the group and not this branch alone"
    return (label, why), whole


def assess(
    services: dict[str, dict[str, str]], sources: dict[str, Source], snaps: list[Snapshot], today: date
) -> list[Result]:
    """Compares the newest snapshot with the older ones and with the list."""
    out = []
    for key, s in sources.items():
        if not any(u in snaps[-1]["pages"] for u in s.pages):
            continue
        service, (own, whole) = services[key], _judge(s, snaps, today)
        r = Result(key, service["name_en"], own, whole)
        for name in CHECKED_FIELDS:
            _check_field(service, s, snaps, name, r)
        if r.unread:
            r.look.append(f"{', '.join(r.unread)} could not be checked, because a page was not read")
        _check_other_source(service, "Facebook, typed by hand", s.fb_phone, s.fb_branch, r)
        _check_register(service, s, snaps, r)
        _check_wording(s, snaps, r)
        for url in s.pages:
            page = snaps[-1]["pages"].get(url)
            if page and page["outcome"] != "ok":
                r.problems.append(f"{page['outcome'].replace('_', ' ')}: {url} ({page['detail']})")
        out.append(r)
    return out


# Accepting changes -----------------------------------------------------------


def apply_changes(list_path: Path, changes_path: Path, out_path: Path) -> int:
    """Writes a new list with the rows a person marked yes. Never edits the original or its status."""
    if out_path.exists():
        raise ValueError(f"{out_path} already exists")
    with open(list_path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        columns, rows = list(reader.fieldnames or []), list(reader)
    by_key = {r["key"]: r for r in rows}
    with open(changes_path, encoding="utf-8", newline="") as f:
        accepted = [c for c in csv.DictReader(f) if c["accept"].strip().lower() == "yes"]
    for c in accepted:
        where = f"{c['key']} {c['field']}"
        if c["field"] not in CHECKED_FIELDS or c["key"] not in by_key:
            raise ValueError(f"{where}: not something this can change")
        if not c["new"].strip():
            raise ValueError(f"{where}: accepted, but the new value is blank")
        if by_key[c["key"]][c["field"]] != c["old"]:
            raise ValueError(f"{where}: the list has changed since this report, so run the check again")
        by_key[c["key"]][c["field"]] = c["new"].strip()
    with open(out_path, "x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return len(accepted)
