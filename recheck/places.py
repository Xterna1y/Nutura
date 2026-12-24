"""Finds the Google place of each service, so the app can show its photo. Only the place id is kept."""

import json
import re
import urllib.request
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

from recheck.extract import digits

URL = "https://places.googleapis.com/v1/places:searchText"
FIELDS = "id,displayName,formattedAddress,internationalPhoneNumber,businessStatus"
Search = Callable[[str], list[dict[str, Any]]]

# Words many homes share, so they say nothing about which home it is.
_COMMON = set(
    """aged amal and bhd branch care center centre charity clinic dan day daycare elder elderly emas
    folk folks for group harian health healthcare hill home homes hospital house jagaan jaya
    kebajikan klang kuala life living lumpur malaysia medical memory nursing of old orang penjagaan
    persatuan pertubuhan petaling pusat residence residences rest retirement rumah sdn selangor
    senior seniors service services shah subang the tua village warga wellness
    """.split()
)
_ROAD = r"(?:jalan|jln|lorong|lrg|persiaran|lebuh|lebuhraya|lintang)"


@dataclass(frozen=True)
class Match:
    place_id: str = ""
    note: str = ""
    closed: bool = False


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]{2,}", text.lower())) - _COMMON


def _road(address: str) -> str:
    """'jalan ss 2/3' as 'ss2/3', or blank."""
    m = re.search(rf"\b{_ROAD}\s+([^,]+)", address.lower())
    if not m:
        return ""
    name = re.split(r"\b(?:seksyen|section|taman|kampung|kg|bandar|off|di|\d{5})\b", m[1])[0]
    return re.sub(r"[^a-z0-9/]", "", name)


def _numbers(address: str) -> set[str]:
    """The house or lot numbers, which come before the road."""
    before, *after = re.split(rf"\b{_ROAD}\b", address.lower())
    return set(re.findall(r"\b[a-z]?\d+[a-z]?\b", before)) if after else set()


def _same_place(ours: str, theirs: str, same_name: bool, same_phone: bool) -> bool:
    if not set(re.findall(r"\b\d{5}\b", ours)) & set(re.findall(r"\b\d{5}\b", theirs)):
        return False
    if not _numbers(ours):
        return same_name or same_phone  # a hospital, say
    if not _numbers(theirs):
        return same_name and same_phone
    # Branches can share a name, a phone and a postcode, so the house and road decide.
    same_house = bool(_numbers(ours) & _numbers(theirs)) and _road(ours) == _road(theirs)
    return same_house and (same_name or same_phone)


def choose(name: str, address: str, phones: Iterable[str | None], found: list[dict[str, Any]]) -> Match:
    known = {digits(p) for p in phones if p}
    for x in found:
        title = x.get("displayName", {}).get("text", "")
        same_phone = digits(x.get("internationalPhoneNumber", "")) in known
        same_name = bool(_words(name) & _words(title))
        if _same_place(address, x.get("formattedAddress", ""), same_name, same_phone):
            return Match(x["id"], title, x.get("businessStatus") == "CLOSED_PERMANENTLY")
    return Match(note="nothing at that address" if found else "nothing found")


def google(key: str) -> Search:
    def search(text: str) -> list[dict[str, Any]]:
        request = urllib.request.Request(
            URL,
            json.dumps({"textQuery": text, "pageSize": 5, "regionCode": "MY"}).encode(),
            {
                "Content-Type": "application/json",
                "X-Goog-Api-Key": key,
                "X-Goog-FieldMask": ",".join(f"places.{f}" for f in FIELDS.split(",")),
            },
        )
        with urllib.request.urlopen(request, timeout=20) as r:
            return json.load(r).get("places", [])

    return search


def match(conn: Any, search: Search, again: bool = False) -> list[str]:
    """One search for each place people can visit. Places already matched are skipped."""
    rows = conn.execute(
        """select s.id::text, s.name_en, s.address, p.phone, p.whatsapp
           from service s join provider p on p.id = s.provider_id
           where s.availability in ('active', 'draft') and not s.is_demo
             and s.delivery_mode not in ('home', 'both')
             and s.address is not null and s.description_en <> '' and (%s or s.google_place_id is null)
           order by s.name_en""",
        [again],
    ).fetchall()
    with ThreadPoolExecutor(5) as pool:
        found = list(pool.map(lambda r: search(f"{r['name_en']}, {r['address']}"), rows))
    out = []
    for r, places in zip(rows, found, strict=True):
        m = choose(r["name_en"], r["address"], (r["phone"], r["whatsapp"]), places)
        conn.execute("update service set google_place_id = %s where id = %s", [m.place_id or None, r["id"]])
        closed = ". GOOGLE SAYS IT IS CLOSED, so check it" if m.closed else ""
        out.append(f"{'matched' if m.place_id else 'NO PHOTO'}: {r['name_en']} ({m.note}){closed}")
    return out
