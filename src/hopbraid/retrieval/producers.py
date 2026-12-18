"""Promote feasible producer chains for the leading candidates. Never dispatch."""

from collections import defaultdict

from .facts import Fact, Rule, closure


def expand(
    order: list[str], rules: dict[str, Rule], known: frozenset[Fact], *, depth=2, width=3, anchors=3
) -> list[str]:
    if not (1 <= depth <= 4 and 1 <= width <= 8 and 1 <= anchors <= 10):
        raise ValueError("invalid expansion limits")
    if len(order) != len(set(order)):
        raise ValueError("duplicate candidate")
    producers = defaultdict(list)
    for key in order:
        if key in rules:
            for value in rules[key].gives:
                producers[value].append(key)

    result = {}
    for root in order[:anchors]:
        result[root] = None
        if root not in rules:
            continue
        candidates = {}
        frontier = rules[root].needs - known
        visited = set()
        for _ in range(depth):
            following = set()
            for value in sorted(frontier - visited):
                visited.add(value)
                for key in producers[value][:width]:
                    if key != root:
                        candidates[key] = rules[key]
                        following.update(rules[key].needs - known)
                        if len(candidates) >= 64:
                            break
                if len(candidates) >= 64:
                    break
            if len(candidates) >= 64:
                break
            frontier = following
        reached = set(known)
        routes = {}
        for _ in range(depth):
            new = {}
            for key, rule in candidates.items():
                if rule.needs <= reached:
                    for value in rule.gives - reached:
                        new.setdefault(value, key)
            routes.update(new)
            reached.update(new)

        def include(value: Fact, paths=routes):
            if value in paths:
                key = paths.pop(value)
                result[key] = None
                for need in sorted(rules[key].needs):
                    include(need, paths)

        for value in sorted(rules[root].needs):
            include(value)
    return list(result) + [k for k in order if k not in result]


def missing(order: list[str], rules: dict[str, Rule], known: frozenset[Fact], k: int):
    reached = closure([rules[key] for key in order[:k] if key in rules], known)
    return {key: sorted(rules[key].needs - reached) for key in order[:k] if key in rules}
