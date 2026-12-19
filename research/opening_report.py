"""Recompute the diagnostic ledger from private journals. No model calls."""

import csv
import json
from pathlib import Path

from hopbraid.demo.world import fixture
from hopbraid.runtime.journal import playback
from research.judge import judge
from research.opening import assignments


def classify(case, data):
    verdict = judge(case, data)
    actions = [d for d in data if "action" in d]
    reads = [d for d in actions if d["action"] == "read" and "result" in d]
    wrong = sum(
        r["result"] is not None and case[1] != "D"
        for i, r in enumerate(data, 1)
        if i in verdict.wrong
    )
    missed = case[1] == "C" and not any(
        d["action"] == "search" and d.get("result") for d in actions
    )
    if verdict.result != "unsupported":
        stage = "none"
    elif data[-1].get("error") not in (None, "decision limit"):
        stage = "execution"
    elif missed:
        stage = "retrieval"
    elif reads:
        stage = "binding"
    else:
        stage = "planning"
    return {
        "result": verdict.result,
        "stage": stage,
        "wrong_records": wrong,
        "unjustified_reads": len(reads) if case[1] == "D" else 0,
        "null_reads": sum(r["result"] is None for r in reads),
        "denials": sum("denied" in d for d in actions),
        "actions": " ".join(d["action"] for d in actions),
    }


def summarize(folder, cells=assignments):
    for case, arm in cells():
        cell = folder / f"{case}-{arm}"
        metadata = json.loads(cell.with_suffix(".json").read_text())
        rows = playback(cell.with_suffix(".sqlite"), metadata["run"])
        data = [r["data"] for r in rows]
        if (
            data[0]["arm"] != arm
            or data[0]["source"] != fixture(case).brief
            or metadata["case"] != case
            or metadata["arm"] != arm
        ):
            raise ValueError("assignment mismatch")
        yield (
            {
                "case": case,
                "arm": arm,
                "seconds": metadata["seconds"],
                **classify(case, data),
                **data[-1]["usage"],
            },
            rows,
        )


def export(folder, dest):
    records = list(summarize(folder))
    dest.mkdir(parents=True, exist_ok=True)
    with (dest / "opening.csv").open("w") as file:
        writer = csv.DictWriter(file, fieldnames=list(records[0][0]), lineterminator="\n")
        writer.writeheader()
        for entry, _ in records:
            writer.writerow(entry)
    first = next(rows for entry, rows in records if entry["wrong_records"])
    (dest / "first-error.json").write_text(json.dumps(first, indent=2) + "\n")


if __name__ == "__main__":
    export(Path("artifacts/opening"), Path("research/day05"))
