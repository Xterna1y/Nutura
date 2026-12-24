"""Replays four made-up places over a month of saved pages. Needs no internet and touches no real data."""

import tempfile
from datetime import datetime
from pathlib import Path

from recheck import engine, report
from recheck.fetch import Page

FOLDER = Path(__file__).with_name("demo_pages")
DAYS = ("2026-11-02", "2026-11-09", "2026-11-16", "2026-11-23")


def pages_on(day: str, sources: dict[str, engine.Source]) -> dict[str, Page]:
    """demo_pages/<day>/<key>.html. A missing file means the site did not answer that day."""
    out = {}
    for key, s in sources.items():
        for url in s.pages:
            path = FOLDER / day / f"{key}.html"
            found = path.exists()
            text = path.read_text(encoding="utf-8") if found else ""
            out[url] = Page(url, "ok" if found else "failed", "" if found else "timed out", text)
    return out


def replay(folder: Path, days: tuple[str, ...] = DAYS) -> list[tuple[str, list[engine.Result], str]]:
    """Runs the real engine once per day and returns each day's results and report."""
    services = engine.load_services(FOLDER / "services.csv")
    sources = engine.load_sources(FOLDER / "sources.csv")
    out = []
    for day in days:
        now = datetime.fromisoformat(f"{day}T09:00:00")
        engine.save(engine.snapshot(services, sources, pages_on(day, sources), None, now), folder)
        results = engine.assess(services, sources, engine.load_history(folder), now.date())
        out.append((day, results, report.markdown(results, sources, now.date(), False)))
    return out


def main() -> None:
    print("DEMO: these four places are made up. The engine is the real one, the pages are saved files.\n")
    with tempfile.TemporaryDirectory() as folder:
        runs = replay(Path(folder))
    for day, results, _ in runs:
        print(day)
        for r in results:
            print(f"  {r.name:<28} {r.service[0]:<14} {r.service[1]}")
            for c in r.changes:
                print(f"  {'':<28} CHANGE FOR YOU: {c['field']} {c['old']} -> {c['new']}")
        print()
    print(runs[-1][2])
