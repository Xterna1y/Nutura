"""Finds registered care places that are not in the list. It reports leads and never adds a place."""

import csv
import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

from recheck import extract, jkm, moh
from recheck.engine import Source

COLUMNS = ("why_first", "new", "name", "address", "phone", "kind", "register", "note", "first_seen")
REGISTERS = {
    "JKM elderly": jkm.URL,
    "JKM mixed": jkm.URL,
    "MOH nursing home": moh.PAGE,
}
# The mixed register also holds orphanages and special needs centres. Unclear names are kept.
_CHILDREN = re.compile(r"anak yatim|kanak|kids|child|autis|orphan|asnaf|tahfiz|taska|montessori|baby", re.I)
_AREA = Path(__file__).resolve().parents[1] / "db" / "seed" / "postcode_centroids.csv"
_DEMENTIA = re.compile(r"dementia|alzheimer|memory|memori|ingatan|nyanyuk", re.I)

Row = dict[str, str | None]


@dataclass(frozen=True)
class Lead:
    name: str
    address: str
    phone: str
    kind: str
    why_first: str
    register: str
    note: str
    first_seen: str
    new: bool

    @property
    def id(self) -> str:
        return _id({"name": self.name, "address": self.address})


def _id(row: Row) -> str:
    return re.sub(r"\W+", " ", f"{row['name']} {row['address']}").casefold().strip()


def _numbers(service: dict[str, str]) -> set[str]:
    return {extract.phone(service[k]) or "" for k in ("phone", "whatsapp")} - {""}


def _plot(row: Row) -> set[tuple[str, str]]:
    """Postcode with each lot number. Only long numbers, because house number 9 is everywhere."""
    address = row["address"] or ""
    postcodes = re.findall(r"\b\d{5}\b(?=[^\d]*$)", address)
    return {(p, n) for p in postcodes for n in re.findall(r"\b\d{4,}\b", address) if n != p}


def read() -> list[Row] | None:
    """Every register, or None if any of them could not be read in full."""
    with ThreadPoolExecutor(2) as pool:
        nursing = pool.submit(moh.read)
        elderly, mixed = jkm.read(), jkm.read(jkm.MIXED)  # one site, so one at a time
        homes = nursing.result()
    if elderly is None or mixed is None or homes is None:
        return None
    mixed = [r for r in mixed if not _CHILDREN.search(r["name"] or "")]
    named = {"JKM elderly": elderly, "MOH nursing home": homes, "JKM mixed": mixed}
    return [{**row, "register": name} for name, rows in named.items() for row in rows]


@lru_cache
def klang_valley() -> frozenset[str]:
    """The postcodes the app covers."""
    with open(_AREA, encoding="utf-8", newline="") as f:
        return frozenset(r["postcode"] for r in csv.DictReader(f))


def postcode(address: str) -> str:
    """The last number in the address that is a postcode the app covers, or blank."""
    return next((x for x in reversed(re.findall(r"\b\d{5}\b", address)) if x in klang_valley()), "")


def outside(address: str) -> bool:
    """True if it has a postcode and the app does not cover it. No clear postcode is not proof."""
    return bool(re.search(r"\b\d{5}\b", address)) and not postcode(address)


def _same_place(row: Row) -> tuple[str, str]:
    postcodes = re.findall(r"\b\d{5}\b(?=[^\d]*$)", row["address"] or "")
    return (row["name"] or "").casefold(), "".join(postcodes)


def _why_first(row: Row) -> str:
    reasons = ["name mentions dementia"] if _DEMENTIA.search(row["name"] or "") else []
    # A day centre on the mixed register is usually for children.
    if (row["kind"] or "").casefold() == "harian" and row.get("register") != "JKM mixed":
        reasons.append("day centre")
    return ", ".join(reasons)


def leads(
    register: list[Row],
    services: dict[str, dict[str, str]],
    sources: dict[str, Source],
    seen: dict[str, str],
    today: date,
) -> list[Lead]:
    """Centres not in the list, most relevant first. seen maps earlier rows to the day they appeared."""
    listed = [
        (services[k]["name_en"], jkm.find(register, s.jkm_name, services[k]["postcode"]))
        for k, s in sources.items()
        if s.jkm_name and k in services
    ]
    known = {_id(row) for _, row in listed if row}
    first_register: dict[tuple[str, str], str | None] = {}
    out = []
    for row in {_id(r): r for r in register}.values():
        if _id(row) in known or outside(row["address"] or ""):
            continue
        if first_register.setdefault(_same_place(row), row.get("register")) != row.get("register"):
            continue  # the same name and postcode on a second register
        same_phone = [s for s in services.values() if row["phone"] in _numbers(s)]
        if any(s["postcode"] and s["postcode"] in (row["address"] or "") for s in same_phone):
            continue  # same number and same postcode is the place we already have
        same_plot = [name for name, x in listed if x and _plot(x) & _plot(row)]
        note = ""
        if same_plot:
            note = f"same lot and postcode as {same_plot[0]}, probably the same place"
        elif same_phone:
            note = f"same phone as {same_phone[0]['name_en']}, maybe another branch"
        if row.get("register") == "JKM mixed":
            note = "; ".join(x for x in (note, "mixed register, so it may not be for older people") if x)
        out.append(
            Lead(
                name=row["name"] or "",
                address=row["address"] or "",
                phone=row["phone"] or "",
                kind={"harian": "day", "kediaman": "residential"}.get(
                    (row["kind"] or "").casefold(), "unknown"
                ),
                why_first=_why_first(row),
                register=row.get("register") or "JKM elderly",
                note=note,
                first_seen=seen.get(_id(row), today.isoformat()),
                new=_id(row) not in seen,
            )
        )
    return sorted(out, key=lambda x: (not x.new, "dementia" not in x.why_first, not x.why_first, x.name))


def load_seen(path: Path) -> dict[str, str]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save(register: list[Row], found: list[Lead], seen: dict[str, str], folder: Path, now: datetime) -> Path:
    """Writes every lead to a CSV, then remembers the register so the next run knows what is new."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"leads_{now:%Y%m%dT%H%M%S}.csv"
    with open(path, "x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows({**x.__dict__, "new": "yes" if x.new else ""} for x in found)
    remembered = {_id(r): now.date().isoformat() for r in register} | seen
    (folder / "seen.json").write_text(json.dumps(remembered, indent=1, sort_keys=True), encoding="utf-8")
    return path


def markdown(found: list[Lead], total: int, first_run: bool, today: date) -> str:
    new = [x for x in found if x.new]
    lines = [
        f"# Places not in your list, {today}",
        "",
        f"The JKM and Health Ministry registers have {total} places to look at in Selangor and Kuala Lumpur.",
        f"{len(found)} are not in your list. "
        + ("This is the first run." if first_run else f"{len(new)} are new since the last run."),
        "Nothing was added. Being registered does not mean a place offers dementia care.",
        "",
        "## Look at these first",
        "",
    ]

    def line(x: Lead) -> str:
        extra = "; ".join(t for t in (x.why_first, x.note) if t)
        return f"- **{x.name}** ({x.kind}) {x.address}, {x.phone or 'no phone'}" + (
            f". {extra}" if extra else ""
        )

    first = [x for x in found if x.why_first]
    lines += [line(x) for x in first] or ["None."]
    if not first_run:
        others = [x for x in new if not x.why_first]
        lines += ["", "## Other new places", ""] + ([line(x) for x in others] or ["None."])
    return "\n".join(lines) + "\n"
