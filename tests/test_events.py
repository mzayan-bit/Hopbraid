import json

import pytest
from pydantic import ValidationError

from hopbraid.contracts.events import RunEvent, validate_history


def event(n, kind, **changes):
    return RunEvent.model_validate_json(
        json.dumps(
            {
                "workspace": "demo",
                "schema_version": "1",
                "run_id": "run1",
                "actor": "tester",
                "plan_id": "a" * 64,
                "sequence": n,
                "recorded_at": "2026-01-01T00:00:00Z",
                "kind": kind,
                **changes,
            }
        )
    )


def test_explicit_revision():
    first = event(1, "started")
    assert first.event_id == "demo/run1/1"
    validate_history(
        [first, event(2, "revised", plan_id="b" * 64), event(3, "finished", plan_id="b" * 64)]
    )
    with pytest.raises(ValidationError):
        event(2, "observed", recorded_at="2026-01-01T00:00:00")


@pytest.mark.parametrize(
    "change", [{"workspace": "other"}, {"plan_id": "c" * 64}, {"run_id": "other"}, {"sequence": 3}]
)
def test_mixed_history(change):
    with pytest.raises(ValueError):
        validate_history([event(1, "started"), event(2, "observed", **change)])


def test_terminal_event():
    with pytest.raises(ValueError):
        validate_history([event(1, "started"), event(2, "finished"), event(3, "observed")])
