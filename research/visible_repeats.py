"""Spend the six remaining diagnostic slots on visible-mapping failures only."""

import csv
from pathlib import Path

from research.opening import measure
from research.opening_report import summarize


def selected():
    with Path("research/day05/opening.csv").open() as f:
        rows = list(csv.DictReader(f))
    cells = [
        (r["case"], "docs")
        for r in rows
        if r["arm"] == "docs" and r["case"].endswith("B") and r["wrong_records"] == "1"
    ][:3]
    if cells != [("2B", "docs"), ("3B", "docs"), ("4B", "docs")]:
        raise ValueError("selection drift")
    return cells


def repeat():
    dest = Path("research/day06")
    dest.mkdir(exist_ok=True)
    rows = []
    for i in (1, 2):
        folder = Path(f"artifacts/visible-repeat-{i}")
        measure(folder, selected)
        rows.extend({"repeat": i, **entry} for entry, _ in summarize(folder, selected))
    with (dest / "visible.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    repeat()
