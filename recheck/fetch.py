"""Polite page reader: obeys robots.txt, one request at a time per site, never retries round a block."""

import time
import urllib.error
import urllib.request
import urllib.robotparser
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import quote, urljoin, urlparse

USER_AGENT = "Mozilla/5.0 (compatible; student-directory-check/1.0)"
GAP_SECONDS = 3.0
TIMEOUT_SECONDS = 25
MAX_BYTES = 5_000_000


@dataclass(frozen=True)
class Page:
    """outcome: ok, gone (404 or 410), failed (site trouble) or not_checked (we were asked not to read it)."""

    url: str
    outcome: str
    detail: str = ""
    html: str = ""


class _Moved(Exception):
    pass


def _host(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")


class _SameSite(urllib.request.HTTPRedirectHandler):
    """A redirect to another site is not the provider's page, and we have not read that site's robots.txt."""

    allowed: Callable[[str], bool] = staticmethod(lambda url: True)

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if _host(newurl) != _host(req.full_url):
            raise _Moved(f"moved to {_host(newurl)}")
        if not self.allowed(newurl):
            raise PermissionError("robots.txt disallows the redirect target")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(url: str, allowed: Callable[[str], bool] | None = None) -> str:
    handler = _SameSite()
    if allowed:
        handler.allowed = allowed
    request = urllib.request.Request(quote(url, safe=":/?&=%+#,;@~"), headers={"User-Agent": USER_AGENT})
    with urllib.request.build_opener(handler).open(request, timeout=TIMEOUT_SECONDS) as r:
        return r.read(MAX_BYTES).decode(r.headers.get_content_charset() or "utf-8", "replace")


def _problem(url: str, e: Exception) -> Page:
    if isinstance(e, urllib.error.HTTPError):
        if e.code in (404, 410):
            return Page(url, "gone", f"HTTP {e.code}")
        if e.code < 500:
            return Page(url, "not_checked", f"HTTP {e.code}")
        return Page(url, "failed", f"HTTP {e.code}")
    if isinstance(e, PermissionError):
        return Page(url, "not_checked", str(e))
    return Page(url, "failed", str(getattr(e, "reason", e)) or type(e).__name__)


class Site:
    """One website. Call read() from one thread only."""

    def __init__(self, url: str, get: Callable[..., str] = _get, sleep: Callable[[float], None] = time.sleep):
        self._get, self._sleep = get, sleep
        self._robots = urllib.robotparser.RobotFileParser()
        self._stop: Page | None = None
        try:
            self._robots.parse(get(urljoin(url, "/robots.txt")).splitlines())
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                self._robots.parse([])
            else:
                self._stop = _problem(url, e)
        except Exception as e:  # noqa: BLE001 - any network fault means we could not read the site today
            self._stop = _problem(url, e)
        self._gap = max(GAP_SECONDS, float(self._robots.crawl_delay(USER_AGENT) or 0))

    def _allowed(self, url: str) -> bool:
        return self._robots.can_fetch(USER_AGENT, url)

    def read(self, url: str) -> Page:
        if self._stop:
            return Page(url, self._stop.outcome, f"robots.txt or site: {self._stop.detail}")
        if not self._allowed(url):
            return Page(url, "not_checked", "robots.txt disallows it")
        self._sleep(self._gap)
        try:
            return Page(url, "ok", html=self._get(url, self._allowed))
        except Exception as e:  # noqa: BLE001 - one bad page must not stop the run
            page = _problem(url, e)
            if page.outcome == "not_checked" and isinstance(e, urllib.error.HTTPError):
                self._stop = page  # refused once, so leave the whole site alone
            return page


def fetch_all(urls: Iterable[str]) -> dict[str, Page]:
    """Sites in parallel, pages within a site one by one."""
    sites: dict[str, list[str]] = {}
    for url in dict.fromkeys(urls):
        sites.setdefault(_host(url), []).append(url)

    def read_site(pages: list[str]) -> list[Page]:
        site = Site(pages[0])
        return [site.read(u) for u in pages]

    with ThreadPoolExecutor(12) as pool:
        return {p.url: p for batch in pool.map(read_site, sites.values()) for p in batch}
