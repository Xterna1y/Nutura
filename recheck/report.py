"""The report a person reads, and the changes file they mark."""

import csv
from collections import Counter
from datetime import date
from pathlib import Path

from recheck import status
from recheck.engine import CHANGE_COLUMNS, Result, Source

SIGN_RECHECK_DAYS = 60


def _cell(text: str) -> str:
    return text.replace("|", "/")


def _agreement(r: Result) -> str:
    by_source: dict[str, list[str]] = {}
    for source, fact in r.agrees:
        by_source.setdefault(source, []).append(fact)
    return "; ".join(f"{source} ({', '.join(facts)})" for source, facts in by_source.items())


def markdown(results: list[Result], sources: dict[str, Source], today: date, register_read: bool) -> str:
    counts = Counter(r.service[0] for r in results)
    labels = (status.ACTIVE, status.LIKELY_ACTIVE, status.UNSURE, status.LIKELY_CLOSED)
    lines = [
        f"# Recheck report, {today}",
        "",
        f"{len(results)} services checked. " + ", ".join(f"{x}: {counts[x]}" for x in labels) + ".",
        "Nothing in the list or the database was changed.",
        "",
        "## Is it still running?",
        "",
        "| Service | This service | Why | The organisation |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {_cell(r.name)} | {r.service[0]} | {_cell(r.service[1])} | {r.business[0]} |" for r in results
    ]

    lines += ["", "## Changes for you to decide", ""]
    changes = [c for r in results for c in r.changes]
    for c in changes:
        lines.append(
            f"- **{c['key']}** {c['field']}: {c['old']} -> {c['new'] or 'no single new value'}"
            f" ({c['reason']}) {c['source']}"
        )
    lines += [] if changes else ["None."]
    closed = [r for r in results if r.service[0] == status.LIKELY_CLOSED]
    lines += [f"- **{r.key}** looks closed: {r.service[1]}. Consider setting it to retired." for r in closed]

    for title, attr in (("Worth a look", "look"), ("Pages not read this time", "problems")):
        lines += ["", f"## {title}", ""]
        found = [f"- **{r.key}** {x}" for r in results for x in getattr(r, attr)]
        lines += found or ["None."]

    lines += ["", "## Facts confirmed by a source", ""]
    lines += [f"- **{r.key}** {_agreement(r)}" for r in results if r.agrees] or ["None."]
    if not register_read:
        lines += ["", "The JKM register was not read this time, so it was not used."]

    lines += ["", "## Facebook pages to open by hand", ""]
    lines.append("Type the newest post date into sign_date in recheck/sources.csv.")
    due = []
    for r in results:
        s = sources[r.key]
        if s.facebook and (not s.sign_date or (today - s.sign_date).days > SIGN_RECHECK_DAYS):
            due.append(f"- **{r.key}** last seen {s.sign_date or 'never'}: {s.facebook}")
    lines += due or [f"None due. Every date is under {SIGN_RECHECK_DAYS} days old."]
    return "\n".join(lines) + "\n"


def write(folder: Path, name: str, text: str, results: list[Result]) -> tuple[Path, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    report, changes = folder / f"{name}.md", folder / f"{name}_changes.csv"
    report.write_text(text, encoding="utf-8")
    with open(changes, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, CHANGE_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(c for r in results for c in r.changes)
    return report, changes
