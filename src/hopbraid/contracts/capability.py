"""Common metadata for registered tools. No execution permissions are implied."""

from typing import Literal, Self

from pydantic import model_validator

from .base import Digest, Name, Record, Text


class FieldClaim(Record):
    path: Text
    kind: Literal["integer", "number", "string", "boolean", "object", "array", "null"]
    entity: Name | None = None
    namespace: Name | None = None
    scope: Name | None = None
    basis: Literal["declared", "inferred"]


class Capability(Record):
    source: Literal["mcp", "openapi", "python"]
    provider: Name
    operation: Name
    description: Text
    contract_digest: Digest
    inputs: tuple[FieldClaim, ...]
    outputs: tuple[FieldClaim, ...] | None = None
    effect: Literal["read", "write", "unknown"] = "unknown"
    permissions: tuple[Name, ...] = ()

    @model_validator(mode="after")
    def check_fields(self) -> Self:
        for fields in (self.inputs, self.outputs or ()):
            if len({f.path for f in fields}) != len(fields):
                raise ValueError("duplicate field path")
            if any(f.workspace != self.workspace for f in fields):
                raise ValueError("foreign field claim")
        return self

    @property
    def capability_id(self) -> str:
        return f"{self.workspace}/{self.source}/{self.provider}/{self.operation}"

    @property
    def revision(self) -> str:
        return self.digest("capability")
