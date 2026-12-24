"""python -m recheck <command>. Run it with --help to see the commands."""

import argparse
import json
import os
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
    register = discover.read()
    if register is None:
        raise ValueError("a register could not be read in full, so nothing was compared or saved")
    found = discover.leads(register, services, sources, seen, now.date())
    print(discover.markdown(found, len(register), not seen, now.date()))
    print("Full list:", discover.save(register, found, seen, folder, now), sep="\n  ")


def _database(args: argparse.Namespace):
    from recheck import store  # here, so the commands above work without psycopg

    url = os.environ.get("RECHECK_DATABASE_URL", "")
    if not url:
        raise ValueError("set RECHECK_DATABASE_URL first")
    return store, store.connect(url, args.live)


def add_drafts(args: argparse.Namespace) -> None:
    store, conn = _database(args)
    register = discover.read()
    if register is None:
        raise ValueError("a register could not be read in full, so nothing was saved")
    services, sources = engine.load_services(args.list), engine.load_sources()
    found = discover.leads(register, services, sources, {}, datetime.now().date())
    with conn:
        print(f"{store.add_drafts(conn, found)} new drafts, {len(found)} places on the registers")


def collect(args: argparse.Namespace) -> None:
    store, conn = _database(args)
    with conn:
        print(*store.collect(conn, args.ids or None), sep="\n")


def todo(args: argparse.Namespace) -> None:
    store, conn = _database(args)
    with conn:
        print(json.dumps(store.todo(conn, args.need, args.limit), indent=1, ensure_ascii=False))


def review(args: argparse.Namespace) -> None:
    store, conn = _database(args)
    with conn:
        lines = store.review(conn, json.loads(args.file.read_text(encoding="utf-8")))
    print(*lines, sep="\n")
    if any(x.startswith("NOT") for x in lines):
        sys.exit(1)


def ready(args: argparse.Namespace) -> None:
    store, conn = _database(args)
    with conn:
        rows = store.ready(conn)
    for r in rows:
        print(f"\n{r['name_en']}  [{r['id']}]\n  {r['category_code']}, {r['address']}, {r['phone']}")
        print(f"  {r['description_en']}\n  {r['website'] or 'no website'}", *r["social_links"].values())
        for x in r["look"]:
            print(f"  look: {x['field']} {x['outcome']}: {x['value']}")
    print(f"\n{len(rows)} drafts are ready for you to check")


def approve(args: argparse.Namespace) -> None:
    store, conn = _database(args)
    with conn:
        print(*store.approve(conn, args.ids, datetime.now().date()), sep="\n")


def places(args: argparse.Namespace) -> None:
    from recheck import places as google

    key = os.environ.get("GOOGLE_MAPS_API_KEY", "")
    if not key:
        raise ValueError("set GOOGLE_MAPS_API_KEY first")
    _, conn = _database(args)
    with conn:
        print(*google.match(conn, google.google(key), args.again), sep="\n")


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
    for name, go, text in (
        ("drafts", add_drafts, "save places from the registers in the database as hidden drafts"),
        ("collect", collect, "read the drafts' websites and save facts and social links"),
        ("todo", todo, "print the places the assistant should work on, as JSON"),
        ("review", review, "check and save the assistant's findings from a JSON file"),
        ("ready", ready, "list the finished drafts for a person to check"),
        ("approve", approve, "show drafts in the app as verified. For a person only"),
        ("places", places, "match places to Google, so the app can show a photo"),
    ):
        c = commands.add_parser(name, help=text)
        c.add_argument("--live", action="store_true", help="allow a database that is not on this computer")
        c.set_defaults(go=go)
        if name == "drafts":
            c.add_argument("--list", type=Path, default=ROOT / "db/seed/services_real.csv")
        elif name == "todo":
            c.add_argument("--need", choices=("website", "description"), required=True)
            c.add_argument("--limit", type=int, default=10)
        elif name == "review":
            c.add_argument("file", type=Path)
        elif name == "places":
            c.add_argument("--again", action="store_true", help="also redo places already matched")
        elif name in ("collect", "approve"):
            c.add_argument("ids", nargs="+" if name == "approve" else "*")
    d = commands.add_parser("demo", help="replay made-up places, no internet needed")
    d.set_defaults(go=lambda args: demo.main())
    args = parser.parse_args()
    try:
        args.go(args)
    except (ValueError, FileNotFoundError) as e:
        sys.exit(f"recheck: {e}")


if __name__ == "__main__":
    main()
