"""Judgments authored independently of indexed fields and producer logic."""

from math import log2

JUDGMENTS = (
    ("read_issue", "translate_issue", "link_issue"),
    ("read_build", "translate_build", "link_build"),
    ("read_incident", "translate_incident", "link_incident"),
    ("read_release", "translate_release", "link_release"),
    ("read_artifact", "translate_artifact", "link_artifact"),
    ("read_review", "translate_review", "link_review"),
    ("read_deployment", "translate_deployment", "link_deployment"),
    ("read_alert", "translate_alert", "link_alert"),
)


def evaluate(index: int, operations: list[str], k: int):
    if k not in {5, 10} or len(set(operations)) != len(operations):
        raise ValueError("invalid ranking or cutoff")
    target, left, right = JUDGMENTS[index]
    top = operations[:k]
    ranks = [i for i, key in enumerate(top, 1) if key in {target, left, right}]
    coverage = max(len({target, via}.intersection(top)) / 2 for via in (left, right))
    return {
        "coverage": coverage,
        "complete": int(coverage == 1),
        "recall": len(ranks) / 3,
        "precision": len(ranks) / k,
        "rr": 1 / ranks[0] if ranks else 0,
        "ndcg": sum(1 / log2(i + 1) for i in ranks) / sum(1 / log2(i + 1) for i in range(1, 4)),
    }
