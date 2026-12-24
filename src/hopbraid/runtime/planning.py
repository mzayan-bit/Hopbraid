"""Read-only planning strategies sharing a typed, dependency-checked scheduler."""

from dataclasses import asdict
from graphlib import TopologicalSorter

from hopbraid.contracts.workflow import Plan

from .branches import schedule
from .revisions import compare, revise

STRATEGIES = ("complete", "incremental", "hybrid")


def reusable(old, new, results, pure):
    """Host asserts immutability and current validity of each reusable input."""
    eligible = set(compare(old, new).retained) & set(pure)
    kept = {}
    graph = {s.key: s.requires for s in new.steps}
    for key in TopologicalSorter(graph).static_order():
        if (
            key in eligible
            and key in results
            and results[key].status == "completed"
            and all(p in kept for p in graph[key])
        ):
            kept[key] = results[key]
    return kept


async def interpret(
    plan: Plan,
    strategy,
    reads,
    authorize,
    record,
    revision,
    *,
    checkpoint=None,
    pause=False,
    budget=None,
):
    if strategy not in STRATEGIES:
        raise ValueError("invalid strategy")
    steps = {s.key: s for s in plan.steps}
    order = list(TopologicalSorter({k: s.requires for k, s in steps.items()}).static_order())
    if pause:
        groups = [tuple(steps[k] for k in ("source", "logs"))]
    elif strategy == "incremental":
        groups = [
            tuple(steps[k] for k in order[:n])
            for n in range(order.index("logs") + 1 if checkpoint else 1, len(order) + 1)
        ]
    elif strategy == "hybrid" and "discover" in steps:
        groups = [
            tuple(
                s.model_copy(update={"missing": ("producer discovery",)})
                if s.key == "resolve"
                else s
                for s in plan.steps
            ),
            plan.steps,
        ]
    else:
        groups = [plan.steps]
    previous = None
    results = {}
    if checkpoint:
        previous, results = checkpoint
    emitted = set()
    for i, group in enumerate(groups):
        reason = "pause after source" if pause else f"{strategy} stage {i + 1}"
        if (
            "discover" in results
            and results["discover"].status == "completed"
            and not results["discover"].result["resolver"]
        ):
            group = tuple(
                s.model_copy(update={"missing": ("project number",)}) if s.key == "resolve" else s
                for s in group
            )
        current = revise(previous or plan, group, reason)
        cached = {}
        if previous:
            if checkpoint and i == 0:
                cached = reusable(previous, current, results, {"source", "logs"})
            else:
                stable = compare(previous, current).retained
                cached = {k: v for k, v in results.items() if k in stable}
        revision(current, asdict(compare(previous or plan, current)), sorted(cached))

        def observe(step, outcome, seen=emitted, cache=cached, index=i):
            if (step.key not in seen or step.key not in cache) and not (
                strategy == "hybrid"
                and len(groups) > 1
                and index == 0
                and step.key in {"read", "resolve", "report"}
            ):
                record(step, outcome)
                seen.add(step.key)

        results = await schedule(current, reads, authorize, observe, retained=cached, budget=budget)
        previous = current
    return current, results
