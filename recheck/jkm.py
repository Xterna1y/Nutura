"""Reads the public JKM register of care centres for Selangor (35) and Kuala Lumpur (26)."""

import html
import re

from recheck.extract import phone
from recheck.fetch import Site

URL = "https://www.jkm.gov.my/bm/perkhidmatan-utama/pusat-jagaan/senarai-pusat-jagaan-berdaftar-mykendiri"
STATES = ("35", "26")
ELDERLY, MIXED = "Kat_2", "Kat_4"


def _clean(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def parse(page: str) -> tuple[int, list[dict[str, str | None]]]:
    """The total the register claims, and the rows on this page."""
    total = re.search(r"([\d,]+) pusat jagaan dijumpai", page)
    if not total:
        raise ValueError("the register page layout has changed")
    rows = []
    for row in re.findall(r'(?s)<tr id="pj-\d+">(.*?)</tr>', page):
        name = re.search(r"(?s)<th[^>]*>(.*?)</th>", row)
        address = re.search(r"(?s)<td>(.*?)(?:<a |</td>)", row)
        kind = re.search(r'(?s)pj-cat__type">(.*?)</span>', row)
        tel = re.search(r'href="tel:([^"]*)', row)
        rows.append(
            {
                "name": _clean(name.group(1)) if name else "",
                "address": _clean(address.group(1)) if address else "",
                "kind": _clean(kind.group(1)) if kind else "",
                "phone": phone(tel.group(1)) if tel else None,
            }
        )
    return int(total.group(1).replace(",", "")), rows


def read(category: str = ELDERLY) -> list[dict[str, str | None]] | None:
    """Every row, or None if any part could not be read. A partial register cannot show an absence."""
    site = Site(URL)
    out: list[dict[str, str | None]] = []
    for state in STATES:
        start, total = 0, 1
        while start < total:
            page = site.read(f"{URL}?negeri={state}&kategori={category}&start={start}")
            if page.outcome != "ok":
                return None
            try:
                total, rows = parse(page.html)
            except ValueError:
                return None
            if not rows and start < total:
                return None
            out += rows
            start += len(rows)
    return out


def find(register: list[dict[str, str | None]], name: str, postcode: str) -> dict[str, str | None] | None:
    """Exact name and same postcode. Close names are different centres often enough to matter."""
    for row in register:
        if (row["name"] or "").casefold() == name.casefold() and postcode in (row["address"] or ""):
            return row
    return None
