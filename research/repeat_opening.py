"""Repeat the first three simple-arm wrong-record cases twice, separately."""

import csv
from pathlib import Path

from research.opening import measure
from research.opening_report import summarize


def flagged():
    return [(case, "simple") for case in ("1C", "3C", "4C")]


if __name__ == "__main__":
    rows = []
    for i in (1, 2):
        folder = Path(f"artifacts/opening-repeat-{i}")
        measure(folder, flagged)
        rows.extend({"repeat": i, **entry} for entry, _ in summarize(folder, flagged))
    with Path("research/day05/repeats.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
