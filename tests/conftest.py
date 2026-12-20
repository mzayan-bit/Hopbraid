import pytest

from hopbraid.runtime.checkpoints import Pending


@pytest.fixture
def pending():
    return Pending.model_validate_json(
        """{
       "schema_version":"1","workspace":"test","run_id":"run1","sequence":4,
       "plan_id":"HASH","branch":"report","operation":"create_issue",
       "capability_revision":"HASH","target":"project-42","arguments_digest":"HASH",
       "policy_revision":"HASH","reason":"external change","effect":"create one issue",
       "expires_at":"9999-01-01T00:00:00Z","remaining_tokens":80,"remaining_calls":2,
       "completed":["lookup"],"result_refs":["HASH"],"binding_refs":["HASH"],"evidence_refs":["HASH"]
    }""".replace("HASH", "a" * 64)
    )
