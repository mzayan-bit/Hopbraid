"""Recompute the published aggregate using only redacted rows, without model access."""

import json

from research.transfer.report import DEST, analyze


def verify():
    data = json.loads(DEST.read_text())
    trials = data["trials"]
    if len({row["digest"] for row in trials}) != len(trials):
        raise ValueError("duplicate evidence digest")
    if analyze(trials) != data:
        raise ValueError("published metric drift")
    print("Verified public pilot arithmetic", len(trials))


if __name__ == "__main__":
    verify()
