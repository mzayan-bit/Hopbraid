"""Scoped evidence for scalar consumer inputs. No model confidence or dispatch."""

from typing import Literal, Self

from pydantic import model_validator

from hopbraid.contracts.base import Name, Record, Text
from hopbraid.contracts.binding import Binding, Candidate, Evidence


class Requirement(Record):
    consumer: Name
    input_path: Text
    entity: Name
    namespace: Name
    scope: Name
    subject: Name
    kind: Literal["integer", "string"]
    question: Text


class Observation(Record):
    entity: Name
    namespace: Name
    scope: Name
    subject: Name
    value: int | Text
    relation: Literal["direct", "resolve", "transform"]
    source: Evidence

    @model_validator(mode="after")
    def local(self) -> Self:
        if self.workspace != self.source.workspace:
            raise ValueError("foreign source")
        return self


class Resolution(Record):
    requirement: Requirement
    observations: tuple[Observation, ...]
    binding: Binding

    @property
    def value(self):
        index = self.binding.selected
        return None if index is None else self.observations[index].value

    @model_validator(mode="after")
    def validate_result(self) -> Self:
        if self.workspace != self.requirement.workspace or self.binding != _bind(
            self.requirement, self.observations
        ):
            raise ValueError("invalid resolution")
        return self


def _bind(need, observations):
    candidates = []
    for o in observations:
        if (
            o.workspace != need.workspace
            or o.entity != need.entity
            or o.namespace != need.namespace
            or o.scope != need.scope
            or o.subject != need.subject
            or type(o.value) is not (int if need.kind == "integer" else str)
        ):
            raise ValueError("incompatible observation")
        candidates.append(
            Candidate(
                schema_version="1",
                workspace=need.workspace,
                relation=o.relation,
                producer=o.source.call_id,
                output_path=o.source.output_path,
                support=(o.source.evidence_id,),
                conflicts=tuple(x.source.evidence_id for x in observations if x.value != o.value),
            )
        )
    unique = len({o.value for o in observations}) == 1
    return Binding(
        schema_version="1",
        workspace=need.workspace,
        consumer=need.consumer,
        input_path=need.input_path,
        candidates=tuple(candidates),
        selected=0 if unique else None,
        reason="consistent evidence"
        if unique
        else "conflicting evidence"
        if observations
        else "missing evidence",
    )


def resolve(need: Requirement, observations: tuple[Observation, ...]) -> Resolution:
    if len(observations) > 32:
        raise ValueError("too many candidates")
    return Resolution(
        schema_version="1",
        workspace=need.workspace,
        requirement=need,
        observations=observations,
        binding=_bind(need, observations),
    )
