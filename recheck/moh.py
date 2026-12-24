"""Reads the Health Ministry's public list of licensed private nursing homes (Act 586)."""

import csv
import io

from recheck.fetch import Site

PAGE = "https://hq.moh.gov.my/medicalprac/statistik/"  # links to the sheet below
SHEET = "https://docs.google.com/spreadsheets/d/1G31KErhNmxg6gVe8KFPCj1sLwvnCm9NJ6L752xhpri0"
STATES = ("SELANGOR", "KUALA LUMPUR")


def parse(text: str) -> list[dict[str, str | None]]:
    rows = list(csv.reader(io.StringIO(text)))
    head = next((r for r in rows if "NEGERI" in r and "ALAMAT" in r), None)
    name = next((i for i, c in enumerate(head or []) if c.startswith("NAMA")), None)
    if head is None or name is None:
        raise ValueError("the nursing home sheet layout has changed")
    state, address = head.index("NEGERI"), head.index("ALAMAT")
    return [
        {"name": r[name].strip(), "address": " ".join(r[address].split()), "kind": "Kediaman", "phone": None}
        for r in rows
        if r[0].isdigit() and any(s in r[state].upper() for s in STATES)
    ]


def read() -> list[dict[str, str | None]] | None:
    page = Site(SHEET).read(f"{SHEET}/gviz/tq?tqx=out:csv&headers=0")
    if page.outcome != "ok":
        return None
    try:
        return parse(page.html)
    except ValueError:
        return None
