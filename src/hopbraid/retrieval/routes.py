"""Select bounded, forward-executable read routes from preauthorized metadata."""

from dataclasses import dataclass

from .facts import Fact, Rule


@dataclass(frozen=True)
class Routes:
    producers: tuple[str, ...]
    searched: bool
    missing: frozenset[Fact]
    truncated: bool


def discover(
    goal: Fact,
    known: frozenset[Fact],
    visible: dict[str, Rule],
    search,
    *,
    depth=2,
    width=3,
    limit=6,
) -> Routes:
    """Search at most once. A truncated set cannot justify choosing a unique value."""
    if not 1 <= depth <= 4 or not 1 <= width <= 8 or not 1 <= limit <= 12:
        raise ValueError("invalid producer bounds")
    if goal in known:
        return Routes((), False, frozenset(), False)

    def build(rules, searched):
        if len(rules) > 10000:
            raise ValueError("catalog limit")
        required = {goal}
        seen = set()
        chosen = {}
        truncated = False
        for _ in range(depth):
            following = set()
            for fact in sorted(required - known - seen):
                seen.add(fact)
                matches = [(key, r) for key, r in rules.items() if fact in r.gives]
                if len(matches) > width:
                    truncated = True
                for key, rule in matches[:width]:
                    chosen[key] = rule
                    following.update(rule.needs)
            required = following
        reached = set(known)
        ordered = []
        for _ in range(depth):
            ready = [k for k, r in chosen.items() if r.needs <= reached and k not in ordered]
            if not ready:
                break
            for key in ready:
                reached.update(chosen[key].gives)
                ordered.append(key)
        missing = frozenset({goal} - reached)
        if len(ordered) > limit:
            truncated = True
        return Routes(
            tuple(ordered) if not truncated and not missing else (), searched, missing, truncated
        )

    initial = build(visible, False)
    if not initial.missing or initial.truncated or search is None:
        return initial
    extra = search(goal)
    if any(key in visible and visible[key] != rule for key, rule in extra.items()):
        raise ValueError("capability drift")
    return build(visible | extra, True)
