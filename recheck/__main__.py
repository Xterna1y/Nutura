"""python -m recheck run | apply | discover | demo"""

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from recheck import demo, discover, engine, fetch, jkm, report

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(__file__).with_name("data")


def run(args: argparse.Namespace) -> None:
    services, sources = engine.load_services(args.list), engine.load_sources(args.sources)
    if args.only:
        wanted = args.only.split(",")
        if unknown := set(wanted) - set(sources):
            raise ValueError(f"no sources for: {', '.join(sorted(unknown))}")
        sources = {k: s for k, s in sources.items() if k in wanted}
    if missing := set(sources) - set(services):
        raise ValueError(f"not in the list: {', '.join(sorted(missing))}")
    for key in services.keys() - engine.load_sources(args.sources).keys():
        print(f"Skipped {key}: it has no row in {args.sources}", file=sys.stderr)
    now = datetime.now()
    with ThreadPoolExecutor(1) as pool:
        register = pool.submit(jkm.read) if any(s.jkm_name for s in sources.values()) else None
        pages = fetch.fetch_all(u for s in sources.values() for u in s.pages)
        rows = register.result() if register else None
    saved = engine.save(engine.snapshot(services, sources, pages, rows, now), args.data / "snapshots")
    results = engine.assess(services, sources, engine.load_history(saved.parent), now.date())
    text = report.markdown(results, sources, now.date(), rows is not None)
    written = report.write(args.data / "reports", saved.stem, text, results)
    print(text)
    print("Saved:", saved, *written, sep="\n  ")


def apply(args: argparse.Namespace) -> None:
    count = engine.apply_changes(args.list, args.changes, args.out)
    print(f"{count} accepted changes written to {args.out}. The original list was not touched.")


def find_new(args: argparse.Namespace) -> None:
    services, sources, now = (
        engine.load_services(args.list),
        engine.load_sources(args.sources),
        datetime.now(),
    )
    folder = args.data / "leads"
    seen = discover.load_seen(folder / "seen.json")
    register = jkm.read()
    if register is None:
        raise ValueError("the JKM register could not be read in full, so nothing was compared or saved")
    found = discover.leads(register, services, sources, seen, now.date())
    print(discover.markdown(found, len(register), not seen, now.date()))
    print("Full list:", discover.save(register, found, seen, folder, now), sep="\n  ")


def main() -> None:
    parser = argparse.ArgumentParser(prog="recheck", description="Recheck the real care services.")
    commands = parser.add_subparsers(required=True)
    r = commands.add_parser("run", help="read the pages, save a snapshot, print the report")
    r.add_argument("--list", type=Path, default=ROOT / "db/seed/services_real.csv")
    r.add_argument("--sources", type=Path, default=engine.SOURCES)
    r.add_argument("--data", type=Path, default=DATA)
    r.add_argument("--only", help="comma-separated service keys")
    r.set_defaults(go=run)
    a = commands.add_parser("apply", help="write a new list with the changes you marked yes")
    a.add_argument("changes", type=Path)
    a.add_argument("out", type=Path)
    a.add_argument("--list", type=Path, default=ROOT / "db/seed/services_real.csv")
    a.set_defaults(go=apply)
    n = commands.add_parser("discover", help="list registered care centres that are not in the list")
    n.add_argument("--list", type=Path, default=ROOT / "db/seed/services_real.csv")
    n.add_argument("--sources", type=Path, default=engine.SOURCES)
    n.add_argument("--data", type=Path, default=DATA)
    n.set_defaults(go=find_new)
    d = commands.add_parser("demo", help="replay made-up places, no internet needed")
    d.set_defaults(go=lambda args: demo.main())
    args = parser.parse_args()
    try:
        args.go(args)
    except (ValueError, FileNotFoundError) as e:
        sys.exit(f"recheck: {e}")


if __name__ == "__main__":
    main()
