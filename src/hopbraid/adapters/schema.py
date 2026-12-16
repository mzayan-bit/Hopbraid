"""Conservative projection of flat JSON object contracts shared by local adapters."""

import hashlib
import json
import math
from dataclasses import dataclass

from hopbraid.contracts.capability import Capability, FieldClaim

TYPES = {
    "integer": (int,),
    "number": (int, float),
    "string": (str,),
    "boolean": (bool,),
    "null": (type(None),),
}


def fingerprint(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode()).hexdigest()


@dataclass(frozen=True)
class Shape:
    fields: tuple[FieldClaim, ...]
    required: frozenset[str]

    def check(self, data: object) -> None:
        if not isinstance(data, dict) or not self.required.issubset(data):
            raise ValueError("missing required fields or not an object")
        expected = {field.path: field.kind for field in self.fields}
        for name, value in data.items():
            if name not in expected or type(value) not in TYPES[expected[name]]:
                raise ValueError("unexpected field or type")
            if type(value) is float and not math.isfinite(value):
                raise ValueError("nonfinite value")


def project(workspace: str, schema: dict) -> Shape:
    allowed = {"type", "properties", "title", "description", "required", "additionalProperties"}
    if schema.get("type") != "object" or schema.keys() - allowed:
        raise ValueError("unsupported object schema")
    if type(schema.get("additionalProperties", False)) is not bool:
        raise ValueError("unsupported additional properties schema")
    properties = schema.get("properties", {})
    required = schema.get("required", [])
    if (
        not isinstance(properties, dict)
        or not isinstance(required, list)
        or not set(required) <= properties.keys()
    ):
        raise ValueError("malformed object fields")
    fields = []
    for name, spec in sorted(properties.items()):
        if (
            not isinstance(spec, dict)
            or spec.keys() - {"type", "title", "description", "x-entity", "x-namespace", "x-scope"}
            or spec.get("type") not in TYPES
        ):
            raise ValueError("unsupported field schema")
        fields.append(
            FieldClaim(
                schema_version="1",
                workspace=workspace,
                path=name,
                kind=spec["type"],
                entity=spec.get("x-entity"),
                namespace=spec.get("x-namespace"),
                scope=spec.get("x-scope"),
                basis="declared",
            )
        )
    return Shape(tuple(fields), frozenset(required))


@dataclass(frozen=True)
class Signature:
    capability: Capability
    inputs: Shape
    outputs: Shape | None


def signature(
    *,
    workspace: str,
    provider: str,
    source: str,
    operation: str,
    description: str,
    inputs: dict,
    outputs: dict | None,
    permission: str,
    contract: dict,
) -> Signature:
    ins = project(workspace, inputs)
    outs = project(workspace, outputs) if outputs is not None else None
    cap = Capability(
        schema_version="1",
        workspace=workspace,
        provider=provider,
        source=source,
        operation=operation,
        description=description,
        inputs=ins.fields,
        outputs=None if outs is None else outs.fields,
        permissions=(permission,),
        effect="read",
        contract_digest=fingerprint([contract, inputs, outputs]),
    )
    return Signature(cap, ins, outs)
