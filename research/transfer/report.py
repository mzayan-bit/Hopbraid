"""Verify all receipts, export redacted trial rows and compute paired estimates."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from hopbraid.demo.gateway import Budget

from .freeze import PRIVATE, checksum
from .methods import ARMS, investigate
from .protocol import assignment, prompt
from .public_stats import calculate, paired, usage
from .receiver import Receiver
from .run import LOCK, load
from .scorer import score

__all__ = ["analyze", "export", "paired", "rows", "usage"]
DEST = Path(__file__).parent / "pilot.json"


def replay(w, text, arm, outage=False):
    public = w["public"]
    receiver = Receiver(public["visible"], w["catalog"], w["service"], w["records"], Budget())

    def unavailable():
        raise ConnectionError("controlled catalog outage")

    try:
        report = investigate(
            public,
            text,
            arm,
            unavailable if outage else receiver.search,
            receiver.probe,
            receiver.read,
        )
    except ConnectionError:
        if not outage:
            raise
        report = {"status": "outage"}
    return report, receiver


def rows():
    worlds = load()
    with closing(sqlite3.connect((PRIVATE / "pilot.db").as_uri() + "?mode=ro", uri=True)) as db:
        records = db.execute("SELECT id,cell,result,digest FROM attempts ORDER BY id").fetchall()
    if len(records) != 384 or any(r[2] is None for r in records):
        raise ValueError("unfinished assignments")
    for ix, (cell, row) in enumerate(zip(assignment(), records, strict=True), 1):
        idx, stored, raw, sha = row
        if idx != ix or tuple(json.loads(stored)) != cell or checksum(raw.encode()) != sha:
            raise ValueError("attempt integrity failure")
        cluster, v, seed, arm = cell
        w = worlds[cluster, v]
        r = json.loads(raw)
        report = r["report"]
        result = score(w["oracle"], r["reads"], report)
        outage = None
        if report["status"] not in {"failed", "interrupted"}:
            if prompt(w["public"]) != r["prompt"]:
                raise ValueError("prompt drift")
            reconstructed, receiver = replay(w, r["query"], arm)
            if (reconstructed, receiver.calls, receiver.reads) != (report, r["calls"], r["reads"]):
                raise ValueError("replay mismatch")
            if v == "C":
                interrupted, sim = replay(w, r["query"], arm, True)
                outage = {"status": interrupted["status"], "reads": len(sim.reads)}
        yield {
            "id": idx,
            "cluster": cluster,
            "family": w["family"],
            "shape": w["shape"],
            "variant": v,
            "repeat": 1 if seed == 71 else 2,
            "arm": arm,
            "digest": sha,
            "actions": [x["action"] for x in r["calls"]],
            "error": report.get("error"),
            "inputs": r.get("inputs"),
            "outputs": r.get("outputs"),
            "seconds": r.get("seconds"),
            "outage": outage,
            **result,
        }


def analyze(trials):
    return calculate(trials, list(assignment()), LOCK, ARMS)


def export():
    data = analyze(list(rows()))
    DEST.write_text(json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n")
    print(data["metrics"]["all"], data["usage"])


if __name__ == "__main__":
    export()
