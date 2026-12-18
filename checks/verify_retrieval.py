"""Reconstruct ranking and path coverage without using the retrieval scorer."""

import json
from math import isclose
from pathlib import Path

from hopbraid.retrieval.bm25 import BM25
from research.search_world import SUBJECTS, catalog


def verify():
    run = json.loads(
        Path(__file__).resolve().parents[1].joinpath("research/day04.json").read_text()
    )
    snapshot = catalog()
    assert snapshot.digest == run["snapshot"]
    index = BM25(snapshot.documents())
    tools = {t.operation: t for t in snapshot.tools}
    counts = {}
    for subject, case in zip(SUBJECTS, run["cases"], strict=True):
        methods = case["methods"]
        assert [h.key.split("/")[-1] for h in index.rank(case["query"])] == methods["BM25"]["order"]
        for name, method in methods.items():
            for k in [5, 10]:
                top = [tools[key] for key in method["order"][:k]]
                # These fixtures have one required input and one output per tool.
                # An admissible pair produces the local identifier from an initial
                # reference, then consumes it to return the requested record.
                local = False
                record = False
                for tool in top:
                    (inp,) = tool.inputs
                    (out,) = tool.outputs
                    if (inp.entity, out.entity, inp.scope, out.scope) != (
                        subject,
                        subject,
                        "project",
                        "project",
                    ):
                        continue
                    local |= inp.namespace in {"global", "revision"} and out.namespace == "local"
                    record |= inp.namespace == "local" and out.namespace == "record"
                observed = (int(local) + int(record)) / 2
                assert isclose(observed, method["metrics"][str(k)]["coverage"])
                counts[name, k] = counts.get((name, k), 0) + int(observed == 1)
    print("Complete paths", counts)


if __name__ == "__main__":
    verify()
