import urllib.error

import pytest
from recheck.fetch import Site


def site(pages: dict, sleeps: list | None = None) -> Site:
    def get(url, allowed=None):
        answer = pages[url]
        if isinstance(answer, int):
            raise urllib.error.HTTPError(url, answer, "", {}, None)
        if isinstance(answer, Exception):
            raise answer
        return answer

    return Site("https://x.example/a", get, (sleeps if sleeps is not None else []).append)


ROBOTS, A, B = "https://x.example/robots.txt", "https://x.example/a", "https://x.example/b"


@pytest.mark.parametrize(
    ("answer", "outcome"),
    [
        ("<p>hi</p>", "ok"),
        (404, "gone"),
        (503, "failed"),
        (403, "not_checked"),
        (TimeoutError("slow"), "failed"),
    ],
)
def test_outcomes(answer, outcome):
    assert site({ROBOTS: 404, A: answer}).read(A).outcome == outcome


def test_robots_rules_and_delay_are_obeyed():
    sleeps: list[float] = []
    s = site({ROBOTS: "User-agent: *\nCrawl-delay: 9\nDisallow: /a", B: "ok"}, sleeps)
    assert s.read(A).outcome == "not_checked"
    assert s.read(B).outcome == "ok"
    assert sleeps == [9.0]


@pytest.mark.parametrize(("robots", "outcome"), [(403, "not_checked"), (503, "failed")])
def test_no_page_is_read_when_robots_is_unreadable(robots, outcome):
    assert site({ROBOTS: robots}).read(A).outcome == outcome


def test_one_refusal_stops_the_whole_site():
    s = site({ROBOTS: 404, A: 403})
    assert [s.read(A).outcome, s.read(B).outcome] == ["not_checked", "not_checked"]
