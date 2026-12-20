"""Prefix-matched read controls. No oracle, model, network or live tool access."""

from dataclasses import dataclass

from hopbraid.demo.world import Service

METHODS = ("observed", "typed", "declared", "verify", "discover")


@dataclass(frozen=True)
class Intervention:
    number: int | None
    probes: tuple[str, ...]
    reason: str


def decide(
    service: Service, prefix: list[dict], proposed: int, method: str, remaining: int
) -> Intervention:
    """Reserve one call for the read. Only search can make a hidden producer visible."""
    if method not in METHODS:
        raise ValueError("unknown comparison")
    brief = service.brief
    visible = set(brief["tools"])
    bound = set()
    probes = []

    def result(value, reason):
        return Intervention(value, tuple(probes), reason)

    if remaining < 1:
        return result(None, "budget")
    if method == "observed":
        return result(proposed, "original proposal")
    if brief["namespace"] == "project":
        bound.add(brief["reference"])
    for event in prefix:
        if "result" not in event:
            continue
        if event["action"] == "search":
            visible.update(event["result"])
        if event["action"] in {"resolve", "commit"} and event["action"] in visible:
            bound.add(event["result"])
    if len(bound) > 1:
        return result(None, "conflicting values")
    if method == "typed":
        return result(proposed, "typed match") if proposed in bound else result(None, "unproven")
    if method == "verify":
        if brief["namespace"] == "project":
            return (
                result(proposed, "direct match") if proposed in bound else result(None, "mismatch")
            )
        if "commit" not in visible or remaining < 2:
            return result(None, "verification unavailable")
        probes.append("commit")
        checked = service.revisions.get(brief["revision"])
        if checked != proposed or (bound and checked not in bound):
            return result(None, "mismatch")
        return result(proposed, "verified")
    if bound:
        return result(next(iter(bound)), "reuse declared source")
    if method == "discover" and "resolve" not in visible and "search" in visible and remaining >= 2:
        probes.append("search")
        visible.update(service.catalog())
    if "resolve" in visible and remaining >= 2 + len(probes):
        probes.append("resolve")
        return result(service.directory.get(brief["reference"]), "declared relation")
    return result(None, "no available producer")
