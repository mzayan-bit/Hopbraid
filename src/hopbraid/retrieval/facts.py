"""Optimistic monotone reachability over explicitly declared scoped facts."""

from dataclasses import dataclass

from hopbraid.contracts.capability import Capability, FieldClaim


@dataclass(frozen=True, order=True)
class Fact:
    entity: str
    namespace: str
    scope: str
    kind: str = "integer"


def fact(field: FieldClaim) -> Fact | None:
    if field.basis == "declared" and field.entity and field.namespace and field.scope:
        return Fact(field.entity, field.namespace, field.scope, field.kind)
    return None


@dataclass(frozen=True)
class Rule:
    needs: frozenset[Fact]
    gives: frozenset[Fact]

    @classmethod
    def read(cls, tool: Capability):
        required = [fact(f) for f in tool.inputs]
        if tool.effect != "read" or None in required:
            return None
        return cls(frozenset(required), frozenset(v for f in tool.outputs or () if (v := fact(f))))


def closure(rules: list[Rule], known: frozenset[Fact]) -> frozenset[Fact]:
    reached = set(known)
    while True:
        before = len(reached)
        for rule in rules:
            if rule.needs <= reached:
                reached.update(rule.gives)
        if len(reached) == before:
            return frozenset(reached)
