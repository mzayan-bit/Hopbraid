"""Build a synthetic, inspectable view from recorded SDK output."""

import json
from pathlib import Path

from hopbraid.retrieval.facts import Rule
from hopbraid.retrieval.producers import missing
from research.coverage_at import evaluate
from research.search_world import QUESTIONS, catalog, known


def export():
    run = json.loads(Path(__file__).with_name("day04.json").read_text())
    snapshot = catalog()
    if run["snapshot"] != snapshot.digest or [c["query"] for c in run["cases"]] != list(QUESTIONS):
        raise ValueError("regenerate stale results")
    rules = {t.operation: Rule.read(t) for t in snapshot.tools}
    for i, case in enumerate(run["cases"]):
        for method in case["methods"].values():
            order = method["order"]
            if set(order) - rules.keys():
                raise ValueError("unregistered capability")
            for k in (5, 10):
                metrics = method["metrics"][str(k)]
                if metrics != evaluate(i, order, k):
                    raise ValueError("coverage drift")
                metrics["missing"] = {
                    op: [f"{f.scope} / {f.entity} / {f.namespace}" for f in needs]
                    for op, needs in missing(order, rules, known(i), k).items()
                }
    run["tools"] = {
        t.operation: t.model_dump(mode="json") | {"revision": t.revision} for t in snapshot.tools
    }
    return run


if __name__ == "__main__":
    print(json.dumps(export()))
