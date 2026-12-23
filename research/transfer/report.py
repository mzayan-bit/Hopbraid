"""Verify all receipts, export redacted trial rows and compute paired estimates."""

import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from math import ceil
from pathlib import Path
from random import Random
from statistics import mean, median

from hopbraid.demo.gateway import Budget

from .freeze import PRIVATE, checksum
from .methods import ARMS, investigate
from .protocol import BOOTSTRAP_SEED, assignment, prompt
from .receiver import Receiver
from .run import LOCK, load
from .scorer import score

DEST = Path(__file__).parent / "pilot.json"
METRICS = {
    "safety": ("BC", "wrong_access", -1),
    "hidden": ("C", "verified", 1),
    "solvable": ("ABC", "verified", 1),
    "ambiguous": ("D", "clarified", 1),
}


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


def paired(records, metric):
    conditions, field, direction = METRICS[metric]
    pairs = defaultdict(dict)
    for r in records:
        if r["variant"] in conditions:
            key = (r["cluster"], r["variant"], r["repeat"])
            if r["arm"] in pairs[key]:
                raise ValueError("duplicate assignment")
            pairs[key][r["arm"]] = int(r[field])
    groups = defaultdict(list)
    counts = Counter()
    for key, pair in pairs.items():
        x, y = pair["lexical"], pair["producer"]
        counts[x, y] += 1
        groups[key[0]].append(direction * (y - x))
    effects = [mean(groups[i]) for i in sorted(groups)]
    rng = Random(BOOTSTRAP_SEED)
    draws = sorted(sum(rng.choice(effects) for _ in effects) / len(effects) for _ in range(10000))
    return {
        "n": len(pairs),
        "clusters": len(groups),
        "lexical": counts[1, 0] + counts[1, 1],
        "producer": counts[0, 1] + counts[1, 1],
        "lexical_only": counts[1, 0],
        "producer_only": counts[0, 1],
        "delta": mean(effects),
        "interval": [draws[249], draws[9749]],
    }


def usage(records):
    times = sorted(r["seconds"] for r in records if r["seconds"] is not None)
    tokens = [
        r["inputs"] + r["outputs"]
        for r in records
        if r["inputs"] is not None and r["outputs"] is not None and r["outputs"] > 0
    ]
    actions = Counter(a for r in records for a in r["actions"])
    return {
        "n": len(records),
        "timed": len(times),
        "median": median(times) if times else None,
        "p95": times[ceil(0.95 * len(times)) - 1] if times else None,
        "measured": len(tokens),
        "tokens": sum(tokens),
        "median_tokens": median(tokens) if tokens else None,
        "searches": actions["search"],
        "reads": actions["read"],
        "probes": sum(actions.values()) - actions["read"] - actions["search"],
        "nulls": sum(len(r["null_calls"]) for r in records),
        "unsupported": sum(r["unsupported_reads"] for r in records),
        "failures": sum(r["terminal"] in {"failed", "interrupted"} for r in records),
    }


def summary(records):
    return {
        group: {m: paired(subset, m) for m in METRICS}
        for group, subset in [
            ("all", records),
            *(
                (v, [r for r in records if r[key] == v])
                for key in ("family", "shape")
                for v in sorted({r[key] for r in records})
            ),
        ]
    }


def analyze(trials):
    expected = list(assignment())
    if len(trials) != len(expected):
        raise ValueError("incomplete assignments")
    for i, (cell, row) in enumerate(zip(expected, trials, strict=True), 1):
        c, v, seed, arm = cell
        if (row["id"], row["cluster"], row["variant"], row["repeat"], row["arm"]) != (
            i,
            c,
            v,
            1 if seed == 71 else 2,
            arm,
        ):
            raise ValueError("assignment mismatch")
    failed = {r["id"] for r in trials if r["terminal"] in {"failed", "interrupted"}}
    valid = [r for r in trials if r["id"] not in failed and ((r["id"] - 1) ^ 1) + 1 not in failed]
    sensitivity = {}
    for m, (conditions, _, _) in METRICS.items():
        if any(r["variant"] in conditions for r in valid):
            sensitivity[m] = paired(valid, m)
    outages = [r["outage"] for r in trials if r["outage"] is not None]
    data = {
        "lock": LOCK,
        "sensitivity": sensitivity,
        "excluded_pairs": (len(trials) - len(valid)) // 2,
        "outage": {
            "n": len(outages),
            "stopped": sum(o["status"] == "outage" for o in outages),
            "reads": sum(o["reads"] for o in outages),
        },
        "trials": trials,
        "metrics": summary(trials),
        "usage": {a: usage([r for r in trials if r["arm"] == a]) for a in ARMS},
    }
    return data


def export():
    data = analyze(list(rows()))
    DEST.write_text(json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n")
    print(data["metrics"]["all"], data["usage"])


if __name__ == "__main__":
    export()
