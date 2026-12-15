import json

import pytest
from pydantic import ValidationError

from hopbraid.contracts.export import TYPES, schema_catalog

BASE = {"workspace": "lab", "schema_version": "1"}
SHA = "a" * 64
CASES = {
    "Capability": {
        "source": "python",
        "provider": "demo",
        "operation": "read",
        "description": "Read a record",
        "contract_digest": SHA,
        "inputs": [],
    },
    "Evidence": {"run_id": "r1", "call_id": "c1", "output_path": "/id", "payload_digest": SHA},
    "Binding": {
        "consumer": "read",
        "input_path": "/iid",
        "candidates": [],
        "reason": "missing link",
    },
    "Definition": {
        "goal": "Find the issue",
        "editor": "demo",
        "model": "local",
        "retrieval": "bm25",
        "max_calls": 5,
        "max_tokens": 1000,
    },
    "Plan": {
        "definition_id": SHA,
        "catalog_digest": SHA,
        "reason": "first pass",
        "steps": [{**BASE, "key": "read", "missing": ["issue lookup"]}],
    },
    "RunEvent": {
        "run_id": "r1",
        "actor": "demo",
        "plan_id": SHA,
        "sequence": 1,
        "recorded_at": "2026-01-01T00:00:00Z",
        "kind": "started",
    },
}


@pytest.mark.parametrize("cls", TYPES)
def test_wire_format(cls):
    schema = schema_catalog()[cls.__name__]
    assert schema["additionalProperties"] is False
    assert schema["properties"]["schema_version"]["const"] == "1"
    sample = BASE | CASES[cls.__name__]
    instance = cls.model_validate_json(json.dumps(sample))
    assert cls.model_validate_json(instance.canonical()) == instance
    for bad in [{"schema_version": "2"}, {"workspace": ""}, {"extra": "reject"}]:
        with pytest.raises(ValidationError):
            cls.model_validate_json(json.dumps(sample | bad))
