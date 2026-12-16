import pytest

from hopbraid.adapters.schema import project, signature

INPUT = {
    "type": "object",
    "properties": {"id": {"type": "integer", "x-namespace": "local"}},
    "required": ["id"],
}


def test_project_flat_input():
    shape = project("demo", INPUT)
    assert shape.fields[0].namespace == "local"
    shape.check({"id": 4})
    for invalid in ({}, {"id": True}, {"id": "4"}, {"id": 4, "extra": 1}):
        with pytest.raises(ValueError):
            shape.check(invalid)
    with pytest.raises(ValueError):
        project("demo", {"type": "object", "$ref": "unsupported"})


def test_unknown_output_is_preserved():
    args = {
        "workspace": "demo",
        "source": "mcp",
        "provider": "issues",
        "operation": "read",
        "description": "Get issue",
        "inputs": INPUT,
        "permission": "issues.read",
        "contract": {},
    }
    unknown = signature(**args, outputs=None)
    empty = signature(**args, outputs={"type": "object"})
    assert unknown.outputs is unknown.capability.outputs is None
    assert empty.capability.outputs == ()
    assert unknown.capability.revision != empty.capability.revision
