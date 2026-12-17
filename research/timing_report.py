"""Recompute public synthetic measurements from private journals and timing ledgers."""

import csv
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from hopbraid.demo.world import fixture
from hopbraid.runtime.journal import playback
from research.judge import judge


def summarize(folder):
    db = folder / "traces.sqlite"
    config = json.loads((folder / "config.json").read_text())
    ledger = {
        r["run"]: r for r in map(json.loads, (folder / "episodes.jsonl").read_text().splitlines())
    }
    conn = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        runs = conn.execute("SELECT run FROM demo_events WHERE seq=1 ORDER BY rowid").fetchall()
    finally:
        conn.close()
    for (run,) in runs:
        rows = playback(db, run)
        data = [r["data"] for r in rows]
        timing = ledger.get(run, {})
        case = timing.get("case") or json.loads((folder / "recovery.json").read_text())[run]
        if fixture(case).brief != data[0]["source"]:
            raise ValueError("source mismatch")
        start, end = (
            datetime.fromisoformat(r["event"]["recorded_at"]) for r in (rows[0], rows[-1])
        )
        verdict = judge(case, data)
        yield {
            "case": case,
            "commit": config["commit"][:8],
            "seconds": timing.get("seconds", round((end - start).total_seconds(), 3)),
            "clock": "monotonic" if timing else "events",
            "rss_kib": timing.get("rss_kib", ""),
            "result": verdict.result,
            "terminal": rows[-1]["event"]["kind"],
            "wrong": len(verdict.wrong),
            "denied": sum("denied" in d for d in data),
            **data[-1]["usage"],
            "proposals": " ".join(d["choice"]["action"] for d in data if "choice" in d),
        }


if __name__ == "__main__":
    records = [r for name in sys.argv[1:] for r in summarize(Path(name))]
    if sorted(r["case"] for r in records) != [str(i) + v for i in range(1, 4) for v in "ABCD"]:
        raise ValueError("expected one complete timing block")
    writer = csv.DictWriter(sys.stdout, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
