"""Finds registered care centres that are not in the list. It reports leads and never adds a place."""

import csv
import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from recheck import extract, jkm
from recheck.engine import Source

COLUMNS = ("why_first", "new", "name", "address", "phone", "kind", "note", "first_seen")
_DEMENTIA = re.compile(r"dementia|alzheimer|memory|memori|ingatan|nyanyuk", re.I)

Row = dict[str, str | None]


@dataclass(frozen=True)
class Lead:
    name: str
    address: str
    phone: str
    kind: str
    why_first: str
    note: str
    first_seen: str
    new: bool


def _id(row: Row) -> str:
    return re.sub(r"\W+", " ", f"{row['name']} {row['address']}").casefold().strip()


def _numbers(service: dict[str, str]) -> set[str]:
    return {extract.phone(service[k]) or "" for k in ("phone", "whatsapp")} - {""}


def _plot(row: Row) -> set[tuple[str, str]]:
    """Postcode with each lot number. Only long numbers, because house number 9 is everywhere."""
    address = row["address"] or ""
    postcodes = re.findall(r"\b\d{5}\b(?=[^\d]*$)", address)
    return {(p, n) for p in postcodes for n in re.findall(r"\b\d{4,}\b", address) if n != p}


def _why_first(row: Row) -> str:
    reasons = ["name mentions dementia"] if _DEMENTIA.search(row["name"] or "") else []
    if (row["kind"] or "").casefold() == "harian":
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
    out = []
    for row in {_id(r): r for r in register}.values():
        if _id(row) in known:
            continue
        same_phone = [s for s in services.values() if row["phone"] in _numbers(s)]
        if any(s["postcode"] and s["postcode"] in (row["address"] or "") for s in same_phone):
            continue  # same number and same postcode is the place we already have
        same_plot = [name for name, x in listed if x and _plot(x) & _plot(row)]
        note = ""
        if same_plot:
            note = f"same lot and postcode as {same_plot[0]}, probably the same place"
        elif same_phone:
            note = f"same phone as {same_phone[0]['name_en']}, maybe another branch"
        out.append(
            Lead(
                name=row["name"] or "",
                address=row["address"] or "",
                phone=row["phone"] or "",
                kind={"harian": "day", "kediaman": "residential"}.get(
                    (row["kind"] or "").casefold(), "unknown"
                ),
                why_first=_why_first(row),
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
        f"The JKM register has {total} elderly care centres in Selangor and Kuala Lumpur.",
        f"{len(found)} are not in your list. "
        + ("This is the first run." if first_run else f"{len(new)} are new since the last run."),
        "Nothing was added. Being registered does not mean a centre offers dementia care.",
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
        lines += ["", "## Other new centres", ""] + ([line(x) for x in others] or ["None."])
    return "\n".join(lines) + "\n"
