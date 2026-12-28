"""A local, synthetic investigation and historical event viewer."""

import argparse
import json
import sys
from pathlib import Path

from hopbraid.demo.engine import investigate
from hopbraid.runtime.journal import playback


def main(argv=None):
    parser = argparse.ArgumentParser(prog="hopbraid")
    parser.add_argument("--db", type=Path, default=Path("hopbraid.sqlite"))
    parser.add_argument("--json", action="store_true")
    subs = parser.add_subparsers(required=True, dest="command")
    demo = subs.add_parser("demo")
    demo.add_argument("case", choices=[str(i) + v for i in range(1, 9) for v in "ABCD"])
    demo.add_argument("--control", action="store_true", help="scripted fixture without inference")
    subs.add_parser("replay").add_argument("run")
    subs.add_parser("plan", help="compile declared demo reads without execution").add_argument(
        "file", type=Path
    )
    subs.add_parser("backup", help="copy a journal into a new snapshot").add_argument(
        "destination", type=Path
    )
    subs.add_parser("restore", help="restore a snapshot to a new --db path").add_argument(
        "source", type=Path
    )
    args = parser.parse_args(argv)
    if args.command in ("backup", "restore"):
        from hopbraid.runtime.snapshot import snapshot

        count = (
            snapshot(args.db, args.destination)
            if args.command == "backup"
            else snapshot(args.source, args.db)
        )
        print(f"Verified {count} journal runs")
        return 0
    if args.command == "plan":
        from hopbraid.sdk import plan_json

        try:
            with args.file.open("rb") as stream:
                result = plan_json(stream.read(65537))
        except (ValueError, PermissionError, OSError, RecursionError):
            # Validation errors can include raw input and local filenames.
            print("Cannot compile plan. Check file, schema, scope and size.", file=sys.stderr)
            return 2
        print(result)
        return 0
    run = (
        args.run
        if args.command == "replay"
        else investigate(args.db, args.case, scripted=args.control)
    )
    rows = playback(args.db, run)
    if args.json:
        print(json.dumps(rows))
    else:
        config = rows[0]["data"]
        print("SYNTHETIC", config.get("provider", "studio"), run)
        print(config.get("goal") or config.get("source", {}).get("goal", ""))
        for row in rows:
            e, data = row["event"], row["data"]
            origin = data.get("citation", data.get("from"))
            prefix = f"[{origin}] -> " if origin else ""
            print(f"{prefix}[{e['sequence']}] {e['step']}", json.dumps(data, ensure_ascii=True))
    return int(rows[-1]["event"]["kind"] == "failed")
