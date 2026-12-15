import argparse
import json
import sqlite3
from pathlib import Path

from .ledger import ingest, snapshot
from .receiver import MODES, lookup, send


def main():
    parser = argparse.ArgumentParser(description="Offline workflow development fixtures")
    subs = parser.add_subparsers(dest="command", required=True)
    load = subs.add_parser("ingest")
    load.add_argument("database")
    load.add_argument("fixture", type=Path)
    snap = subs.add_parser("snapshot")
    snap.add_argument("database")
    snap.add_argument("tenant")
    snap.add_argument("cutoff")
    for name in ("send", "lookup"):
        sub = subs.add_parser(name)
        sub.add_argument("database")
        sub.add_argument("mode", choices=MODES)
        sub.add_argument("tenant")
        sub.add_argument("action")
        if name == "send":
            sub.add_argument("body")
            sub.add_argument("--lose-ack", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "ingest":
            with args.fixture.open(encoding="utf-8") as stream:
                result = ingest(args.database, stream)
        elif args.command == "snapshot":
            result = snapshot(args.database, args.tenant, args.cutoff)
        elif args.command == "send":
            result = send(args.database, args.mode, args.tenant, args.action, args.body, args.lose_ack)
        else:
            result = lookup(args.database, args.mode, args.tenant, args.action)
    except (ValueError, OSError, LookupError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
