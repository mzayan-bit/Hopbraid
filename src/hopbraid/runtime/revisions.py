"""Immutable plan lineage and transitive invalidation of dependent results."""

from dataclasses import dataclass

from hopbraid.contracts.workflow import Plan, Step


@dataclass(frozen=True)
class Difference:
    added: tuple[str, ...]
    removed: tuple[str, ...]
    changed: tuple[str, ...]
    invalidated: tuple[str, ...]
    retained: tuple[str, ...]


def revise(plan: Plan, steps: tuple[Step, ...], reason: str) -> Plan:
    return Plan.model_validate(
        plan.model_dump() | {"steps": steps, "parent": plan.plan_id, "reason": reason}
    )


def compare(old: Plan, new: Plan) -> Difference:
    if old.workspace != new.workspace or new.parent != old.plan_id:
        raise ValueError("unrelated plan")
    before = {s.key: s for s in old.steps}
    after = {s.key: s for s in new.steps}
    same_context = (old.definition_id, old.catalog_digest) == (
        new.definition_id,
        new.catalog_digest,
    )
    changed = {k for k in before.keys() & after.keys() if before[k] != after[k] or not same_context}
    dirty = changed | (after.keys() - before.keys())
    while True:
        expanded = dirty | {k for k, s in after.items() if dirty.intersection(s.requires)}
        if expanded == dirty:
            break
        dirty = expanded
    return Difference(
        *(
            tuple(sorted(keys))
            for keys in (
                after.keys() - before.keys(),
                before.keys() - after.keys(),
                changed,
                dirty,
                after.keys() - dirty,
            )
        )
    )
