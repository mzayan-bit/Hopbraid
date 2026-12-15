"""Content-addressed workflow snapshots. Unresolved nodes stay in the plan."""

from graphlib import CycleError, TopologicalSorter
from typing import Literal, Self

from pydantic import PositiveInt, model_validator

from .base import Digest, Name, Record, Text


class Definition(Record):
    goal: Text
    editor: Name
    parent: Digest | None = None
    strategy: Literal["hybrid", "incremental", "complete"] = "hybrid"
    retrieval: Name
    model: Text
    max_calls: PositiveInt
    max_tokens: PositiveInt

    @property
    def version_id(self) -> str:
        return self.digest("definition")


class Step(Record):
    key: Name
    capability_revision: Digest | None = None
    requires: tuple[Name, ...] = ()
    missing: tuple[Text, ...] = ()

    @model_validator(mode="after")
    def check_requirements(self) -> Self:
        if self.capability_revision is None and not self.missing:
            raise ValueError("provide a capability or an unresolved requirement")
        if len(set(self.requires)) != len(self.requires):
            raise ValueError("duplicate dependency")
        return self


class Plan(Record):
    definition_id: Digest
    catalog_digest: Digest
    parent: Digest | None = None
    reason: Text
    steps: tuple[Step, ...]

    @model_validator(mode="after")
    def validate_graph(self) -> Self:
        graph = {s.key: s.requires for s in self.steps}
        if not graph or len(graph) != len(self.steps):
            raise ValueError("expected nonempty plan with unique node keys")
        if any(s.workspace != self.workspace for s in self.steps):
            raise ValueError("foreign step")
        if any(k not in graph for deps in graph.values() for k in deps):
            raise ValueError("missing dependency node")
        try:
            TopologicalSorter(graph).prepare()
        except CycleError as exc:
            raise ValueError("cyclic dependencies") from exc
        return self

    @property
    def plan_id(self) -> str:
        return self.digest("plan")
