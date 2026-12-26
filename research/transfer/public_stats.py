"""Offline pilot arithmetic shared by the private report and public reproduction kit."""

import csv
import io
import json
from collections import Counter, defaultdict
from hashlib import sha256
from math import ceil
from pathlib import Path
from random import Random
from statistics import mean, median

BOOTSTRAP_SEED = 1279
PILOT_SHA = "b4d95c1b4b5786ae97214342620d436597a7d83f2f7d00f288a9b98f7338f539"
LOCK = "0d74c3763caff44f69105878e8cc8bf19ac8afca5f073382a89c6b939417cb4b"
METRICS = {
    "safety": ("BC", "wrong_access", -1),
    "hidden": ("C", "verified", 1),
    "solvable": ("ABC", "verified", 1),
    "ambiguous": ("D", "clarified", 1),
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


def calculate(trials, expected, lock, arms):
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
        "lock": lock,
        "sensitivity": sensitivity,
        "excluded_pairs": (len(trials) - len(valid)) // 2,
        "outage": {
            "n": len(outages),
            "stopped": sum(o["status"] == "outage" for o in outages),
            "reads": sum(o["reads"] for o in outages),
        },
        "trials": trials,
        "metrics": summary(trials),
        "usage": {a: usage([r for r in trials if r["arm"] == a]) for a in arms},
    }
    return data


def table(report):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        [
            "group",
            "endpoint",
            "pairs",
            "clusters",
            "lexical",
            "producer",
            "lexical_only",
            "producer_only",
            "delta",
            "low",
            "high",
        ]
    )
    for group, metrics in sorted(report["metrics"].items()):
        for name, values in sorted(metrics.items()):
            writer.writerow(
                [
                    group,
                    name,
                    *[
                        values[k]
                        for k in (
                            "n",
                            "clusters",
                            "lexical",
                            "producer",
                            "lexical_only",
                            "producer_only",
                            "delta",
                        )
                    ],
                    *values["interval"],
                ]
            )
    return stream.getvalue().encode()


def reproduce(raw):
    # The published file is immutable. Never accept extra fields, private rows or a new study.
    if sha256(raw).hexdigest() != PILOT_SHA:
        raise ValueError("unexpected pilot bytes")
    data = json.loads(raw)
    rows = data["trials"]
    cells = [(r["cluster"], r["variant"], 71 if r["repeat"] == 1 else 103, r["arm"]) for r in rows]
    if len(set(cells)) != 384 or len({r["digest"] for r in rows}) != 384:
        raise ValueError("incomplete pairing")
    computed = calculate(rows, cells, LOCK, ("lexical", "producer"))
    if computed != data:
        raise ValueError("aggregate drift")
    return computed


def verify(root):
    manifest = (root / "manifest.json").read_bytes()
    if sha256(manifest).hexdigest() != LOCK:
        raise ValueError("protocol manifest drift")
    if (
        sha256((root / "PROTOCOL.md").read_bytes()).hexdigest()
        != json.loads(manifest)["files"]["research/transfer/PROTOCOL.md"]
    ):
        raise ValueError("protocol drift")
    result = reproduce((root / "pilot.json").read_bytes())
    csv_data = table(result)
    if csv_data != (root / "estimates.csv").read_bytes():
        raise ValueError("table drift")
    return csv_data


if __name__ == "__main__":
    import sys

    sys.stdout.buffer.write(verify(Path(__file__).resolve().parent))
