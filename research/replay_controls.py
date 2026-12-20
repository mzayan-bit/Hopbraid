"""Replay only the recorded synthetic decisions. No external or model calls."""

import csv
import json
import tempfile
from pathlib import Path

from hopbraid.demo.gateway import Choice
from hopbraid.runtime.journal import playback
from research.baselines import run
from research.control_report import evaluate
from research.controls import METHODS
from research.opening import assignments
from research.opening_report import summarize

ROOT = Path(__file__).resolve().parent
DAY = ROOT / "day06"


def extract(folder, dest):
    with dest.open("w") as out:
        for entry, rows in summarize(folder):
            choices = [r["data"]["choice"] for r in rows if r["event"]["step"] == "proposal"]
            print(
                json.dumps({"case": entry["case"], "arm": entry["arm"], "choices": choices}),
                file=out,
            )


def verify():
    with (ROOT / "day05/opening.csv").open() as f:
        original = list(csv.DictReader(f))
    with (DAY / "controls.csv").open() as f:
        comparisons = iter(list(csv.DictReader(f)))
    cases = map(json.loads, (DAY / "choices.jsonl").read_text().splitlines())
    count = 0
    with tempfile.TemporaryDirectory() as directory:
        db = Path(directory) / "scripted.db"
        for entry, record, pair in zip(original, cases, assignments(), strict=True):
            if pair != (entry["case"], entry["arm"]) or pair != (record["case"], record["arm"]):
                raise ValueError("assignment mismatch")
            decisions = iter(record["choices"])

            def replay(context, budget, items=decisions):
                return Choice.model_validate(next(items))

            rows = playback(db, run(db, *pair, decide=replay))
            if next(decisions, None) is not None:
                raise ValueError("unused proposal")
            for key in ("calls", "wrong_records", "unjustified_reads", "null_reads"):
                entry[key] = int(entry[key])
            if entry["calls"] != rows[-1]["data"]["usage"]["calls"]:
                raise ValueError("call drift")
            for method in METHODS:
                result = evaluate(entry, rows, method)
                public = {k: str(v) if v is not None else "" for k, v in result.items()}
                if next(comparisons, None) != public:
                    raise ValueError(f"mismatch for {pair} {method}")
                count += 1
    if next(comparisons, None) is not None:
        raise ValueError("extra rows")
    return count


if __name__ == "__main__":
    print("Verified comparisons", verify())
