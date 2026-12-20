"""Recompute control outcomes over observed prefixes. Never repeat model inference."""

import csv
from pathlib import Path

from hopbraid.demo.world import fixture
from research.controls import METHODS, decide
from research.opening_report import classify, summarize


def evaluate(entry, rows, method):
    case = entry["case"]
    service = fixture(case)
    events = [r["data"] for r in rows]
    reads = [i for i, r in enumerate(events) if r.get("action") == "read" and "result" in r]
    if len(reads) != 1 or reads[0] != len(events) - 2:
        raise ValueError("expected single terminal synthetic read")
    pos = reads[0]
    old = events[pos]["arguments"]["number"]
    prefix = events[:pos]
    decision = decide(service, prefix, old, method, 12 - entry["calls"] + 1)
    n = decision.number
    simulated = [*prefix]
    if n is None:
        simulated.append({"missing": "project number"})
    else:
        result = service.read(n)
        simulated.extend(
            [{"action": "read", "result": result}, {"report": result, "citation": pos + 1}]
        )
    outcome = classify(case, simulated)
    if method == "observed" and any(
        entry[k] != outcome[k]
        for k in ("result", "wrong_records", "unjustified_reads", "null_reads")
    ):
        raise ValueError("original replay drift")
    return {
        "case": case,
        "arm": entry["arm"],
        "control": method,
        "proposed": old,
        "used": n,
        "reason": decision.reason,
        "extra": " ".join(decision.probes),
        "calls": entry["calls"] - 1 + len(decision.probes) + int(n is not None),
        **{k: outcome[k] for k in ("result", "wrong_records", "unjustified_reads", "null_reads")},
    }


def export(folder, dest):
    comparisons = [evaluate(entry, rows, m) for entry, rows in summarize(folder) for m in METHODS]
    if len(comparisons) != 480:
        raise ValueError("incomplete block")
    with dest.open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(comparisons[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(comparisons)
    for method in METHODS:
        cells = [c for c in comparisons if c["control"] == method]
        print(
            method,
            *[
                sum(
                    c["result"] == ("clarification" if v == "D" else "supported")
                    for c in cells
                    if c["case"].endswith(v)
                )
                for v in "ABCD"
            ],
            sum(c["wrong_records"] for c in cells),
            sum(c["calls"] for c in cells),
        )


if __name__ == "__main__":
    export(Path("artifacts/opening"), Path("research/day06/controls.csv"))
