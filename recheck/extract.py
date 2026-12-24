"""Rules that pull checkable facts out of a page. Nothing here guesses: no match means no fact."""

import hashlib
import html
import re
from datetime import date
from typing import Any
from urllib.parse import parse_qs, urldefrag, urljoin, urlparse

# Raise this when a rule below changes, so old snapshots are not mistaken for changed pages.
RULES_VERSION = 1

_PLACEHOLDER = "60123456789"
_PHONE = re.compile(
    r"(?<![\d.])(?!\d\d[.:]\d\d\s?[-–—])(?:\+?60|0)(?:[\s().-]{0,2}\d){7,10}(?!\d)|(?<!\d)1[38]00(?:[\s.-]?\d){6}(?!\d)"
)
_VALID = re.compile(r"60(?:3\d{8}|[4-79]\d{7}|8\d{7}|1[02-46-9]\d{7}|11\d{8}|15\d{8})|1[38]00\d{6}")
_WHATSAPP = re.compile(
    r"(?:wa\.me/|whatsapp\.com/send/?\?(?:[^\"'\s>]*?&)?phone=)(?:\+|%2B)?(\d{9,14})", re.I
)
_POSTCODE = re.compile(r"(?<![\d,.-])(4[0-8]\d{3}|5\d{4}|6[238]\d{3})(?=[\s,]+(?:[A-Z][a-z]|[A-Z]{3}|W\.?P))")
_PRICE = re.compile(r"(?:\bRM|\bMYR)\s?(\d{1,3}(?:,\d{3})+|\d+)(\.\d{2})?(?!\d)", re.I)
_CLOCK = r"(\d{1,2})(?:[:.](\d{2}))?\s?(a\.?m|p\.?m|pagi|pg|petang|ptg)\b\.?"
_HOURS = re.compile(_CLOCK + r"\s?(?:-|–|—|to|until|hingga)\s?" + _CLOCK, re.I)
_HOURS_24 = re.compile(
    r"(?<![\d.,M])(?<!RM )([01]\d|2[0-3])[.:]([0-5]\d)\s?[-–—]\s?"
    r"([01]\d|2[0-3])[.:]([0-5]\d)(?![\d.]|\s?[ap])"
)
_ALWAYS = re.compile(r"\b24\s?/\s?7\b|\b24[\s-]?(?:hours?|jam)\b", re.I)
_MODIFIED = re.compile(
    r"\"dateModified\"\s*:\s*\"(\d{4}-\d{2}-\d{2})|article:modified_time\"\s+content=\"(\d{4}-\d{2}-\d{2})"
)

# Only phrases about the business itself. A bare "closed" is usually opening hours.
_CLOSED = re.compile(
    r"permanently closed|closed permanently|ceased (?:all )?operations?|no longer (?:in operation|operating)"
    r"|(?:have|has) closed down|tutup kekal|ditutup (?:secara )?kekal|berhenti beroperasi"
    r"|this domain (?:name )?is for sale",
    re.I,
)
_PAUSED = re.compile(
    r"(?:currently|temporarily) (?:under maintenance|closed|suspended)"
    r"|not (?:currently )?accepting new (?:residents|clients|patients)|ditutup sementara|tutup sementara",
    re.I,
)


def digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def phone(text: str) -> str | None:
    """Digits with the country code, or None if it is not a Malaysian number."""
    d = digits(text)
    if d.startswith("0"):
        d = "6" + d
    # The pattern can swallow a digit from the next number on the line.
    for end in range(len(d), max(len(d) - 3, 0), -1):
        if _VALID.fullmatch(d[:end]):
            return d[:end]
    return None


def visible_text(page: str) -> str:
    page = re.sub(r"(?is)<!--.*?-->|<(script|style|noscript|svg|template)\b.*?</\1\s*>", " ", page)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page))).strip()


_AFTERNOON = ("pm", "p.m", "petang", "ptg")


def _time(hour: str, minute: str | None, half: str) -> str:
    return f"{int(hour) % 12 + (12 if half.lower() in _AFTERNOON else 0):02d}:{minute or '00'}"


def _phrase(pattern: re.Pattern[str], text: str) -> str | None:
    """The matched words only. The rest of the sentence may name a member of staff."""
    m = pattern.search(text)
    return m.group(0).lower() if m else None


def facts(page: str) -> dict[str, Any]:
    text = visible_text(page)
    links = re.findall(r"href=[\"']tel:([^\"']+)", page, re.I)
    links += re.findall(r"\"telephone\"\s*:\s*\"([^\"]+)", page)
    found = [phone(x) for x in _PHONE.findall(text) + links]
    hours = {f"{_time(*m[:3])}-{_time(*m[3:])}" for m in _HOURS.findall(text)}
    hours |= {f"{a}:{b}-{c}:{d}" for a, b, c, d in _HOURS_24.findall(text)}
    if _ALWAYS.search(text):
        hours.add("24 hours")
    modified = [a or b for a, b in _MODIFIED.findall(page)]
    return {
        "phones": sorted({p for p in found if p and p != _PLACEHOLDER}),
        "whatsapp": sorted(set(_WHATSAPP.findall(html.unescape(page)))),
        "postcodes": sorted(set(_POSTCODE.findall(text))),
        "prices": sorted({float(a.replace(",", "") + b) for a, b in _PRICE.findall(text)}),
        "hours": sorted(hours),
        "modified": max((m for m in modified if _is_date(m)), default=None),
        "closed": _phrase(_CLOSED, text),
        "paused": _phrase(_PAUSED, text),
        "text_hash": hashlib.sha256(text.encode()).hexdigest()[:16],
        "chars": len(text),
    }


def _is_date(text: str) -> bool:
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


SOCIAL = {
    "facebook.com": "facebook",
    "fb.com": "facebook",
    "instagram.com": "instagram",
    "tiktok.com": "tiktok",
    "youtube.com": "youtube",
    "linkedin.com": "linkedin",
    "twitter.com": "x",
    "x.com": "x",
}
# Share buttons, tracking and single posts, not somebody's page.
_NOT_A_PAGE = {"", "sharer", "sharer.php", "share", "share.php", "dialog", "plugins", "tr", "intent", "home"}
_NOT_A_PAGE |= {
    "p",
    "reel",
    "watch",
    "embed",
    "sharearticle",
    "events",
    "hashtag",
    "photo",
    "photo.php",
    "login",
    "ancora_themes",  # makes website templates
}
_USEFUL = (
    "contact",
    "hubungi",
    "price",
    "pricing",
    "rate",
    "harga",
    "dementia",
    "service",
    "about",
    "tentang",
)


def social_page(url: str) -> tuple[str, str] | None:
    """(site, tidy address) if this is a social media page of its own, or None."""
    u = urlparse(html.unescape(url).strip())
    host = u.netloc.lower()
    for start in ("www.", "m.", "web.", "ms-my.", "en-gb."):
        host = host.removeprefix(start)
    parts = [x for x in u.path.split("/") if x]
    if host not in SOCIAL or (parts[0].lower() if parts else "") in _NOT_A_PAGE:
        return None
    if parts[0] == "profile.php":
        number = parse_qs(u.query).get("id")
        return (SOCIAL[host], f"https://www.{host}/profile.php?id={number[0]}") if number else None
    keep = {"people": 3, "pages": 3, "company": 2, "channel": 2, "c": 2, "user": 2}.get(parts[0], 1)
    if len(parts) < min(keep, 2):
        return None
    if parts[0] == "in":
        return None  # a person's own profile
    return SOCIAL[host], f"https://www.{host}/{'/'.join(parts[:keep])}"


def _links(page: str) -> list[str]:
    return [html.unescape(x) for x in re.findall(r"href=[\"']([^\"']+)", page, re.I)]


def social(page: str) -> dict[str, list[str]]:
    out: dict[str, set[str]] = {}
    for found in filter(None, map(social_page, _links(page))):
        out.setdefault(found[0], set()).add(found[1])
    return {k: sorted(v) for k, v in sorted(out.items())}


def useful_pages(page: str, url: str, most: int = 4) -> list[str]:
    """Pages on the same site that are likely to hold contacts, prices or services."""

    def bare(address: str) -> str:
        u = urlparse(address)
        return u.netloc.lower().removeprefix("www.") + u.path.rstrip("/")

    host = urlparse(url).netloc.lower().removeprefix("www.")
    links = {bare(x): x for x in reversed([urldefrag(urljoin(url, x)).url for x in _links(page)])}
    ranked = []
    for short, link in links.items():
        u = urlparse(link)
        path = u.path.lower()
        rank = next((i for i, w in enumerate(_USEFUL) if re.search(rf"(?:^|[/_-]){w}", path)), None)
        same_site = (
            u.scheme in ("http", "https") and short.startswith(host) and u.netloc.lower().endswith(host)
        )
        if same_site and rank is not None and short != bare(url):
            if not re.search(r"\.(?:pdf|jpe?g|png|css|js|xml|webp|svg|ico|zip)$|wp-|/feed", path):
                ranked.append((rank, len(path), link))
    return [link for *_, link in sorted(ranked)[:most]]
