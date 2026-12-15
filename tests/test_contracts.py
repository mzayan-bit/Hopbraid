import json

import pytest
from pydantic import ValidationError

from hopbraid.contracts.base import Record

BASE = {"schema_version": "1", "workspace": "demo"}


def test_wire_identity():
    record = Record(**BASE)
    assert record.canonical() == '{"schema_version":"1","workspace":"demo"}'
    assert Record.model_validate_json(json.dumps(dict(reversed(BASE.items())))) == record
    assert record.digest("plan") != record.digest("run")
    assert record.digest("plan") != Record(schema_version="1", workspace="beta").digest("plan")
    with pytest.raises(ValidationError):
        record.workspace = "other"


@pytest.mark.parametrize(
    "change",
    [{"workspace": "../x"}, {"workspace": ""}, {"schema_version": "2"}, {"unexpected": True}],
)
def test_invalid_inputs(change):
    with pytest.raises(ValidationError):
        Record.model_validate(BASE | change)
