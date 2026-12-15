"""Record the evidence for a proposed transfer without granting execution authority."""

from typing import Literal, Self

from pydantic import model_validator

from .base import Digest, Name, Record, Text


class Evidence(Record):
    run_id: Name
    call_id: Name
    output_path: Text
    payload_digest: Digest
    classification: Literal["public", "internal", "confidential", "restricted", "unknown"] = (
        "unknown"
    )

    @property
    def evidence_id(self) -> str:
        return self.digest("evidence")


class Candidate(Record):
    relation: Literal["direct", "transform", "resolve"]
    producer: Name
    output_path: Text
    support: tuple[Digest, ...] = ()
    conflicts: tuple[Digest, ...] = ()


class Binding(Record):
    consumer: Name
    input_path: Text
    candidates: tuple[Candidate, ...]
    selected: int | None = None
    reason: Text

    @model_validator(mode="after")
    def validate_selection(self) -> Self:
        if any(c.workspace != self.workspace for c in self.candidates):
            raise ValueError("foreign candidate")
        if self.selected is not None:
            if not 0 <= self.selected < len(self.candidates):
                raise ValueError("invalid candidate index")
            chosen = self.candidates[self.selected]
            if not chosen.support or chosen.conflicts:
                raise ValueError("unresolved evidence")
        return self
