import pytest
from pydantic import ValidationError

from hopbraid.contracts.capability import Capability, FieldClaim

BASE = {"schema_version": "1", "workspace": "demo"}
TOOL = {
    **BASE,
    "source": "mcp",
    "provider": "issues",
    "operation": "get",
    "description": "Fetch issue",
    "contract_digest": "a" * 64,
    "inputs": (),
}


def test_revision_tracks_unknown_output_separately():
    first = Capability(**TOOL)
    second = Capability(**TOOL, outputs=())
    assert first.effect == "unknown"
    assert first.capability_id == second.capability_id == "demo/mcp/issues/get"
    assert first.revision != second.revision
    assert Capability.model_validate_json(first.canonical()) == first


def test_bad_field_claims():
    field = FieldClaim(**BASE, path="/id", kind="integer", basis="declared")
    for outputs in [(field, field), (field.model_copy(update={"workspace": "foreign"}),)]:
        with pytest.raises(ValidationError):
            Capability(**TOOL, outputs=outputs)
