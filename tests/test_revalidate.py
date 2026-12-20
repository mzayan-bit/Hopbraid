from dataclasses import replace

import pytest

from hopbraid.runtime.journal import digest
from hopbraid.runtime.revalidate import Current, operation_key


def test_host_authority_and_identity(pending):
    p = pending.model_copy(update={"arguments_digest": digest("{}")})
    current = Current(p, "worker", frozenset(["worker"]), frozenset(["reviewer"]), True, True)
    assert current.check(p, "reviewer", "{}") == "ready"
    for change in [
        {"writers": frozenset()},
        {"available": False},
        {"preconditions": False},
        {"reviewers": frozenset()},
    ]:
        assert replace(current, **change).check(p, "reviewer", "{}") == "denied"
    assert current.check(p, "reviewer", '{"x":1}') == "stale"
    changed = p.model_copy(update={"sequence": 8, "target": "another"})
    assert operation_key(changed) == operation_key(p)
    assert operation_key(p.model_copy(update={"run_id": "new"})) != operation_key(p)


@pytest.mark.parametrize(
    "field",
    [
        "capability_revision",
        "plan_id",
        "policy_revision",
        "evidence_refs",
        "binding_refs",
        "target",
    ],
)
def test_material_changes_require_fresh_review(pending, field):
    p = pending.model_copy(update={"arguments_digest": digest("{}")})
    replacement = ("b" * 64,) if field.endswith("refs") else "b" * 64
    changed = p.model_copy(update={field: replacement})
    current = Current(changed, "x", frozenset("x"), frozenset("x"), True, True)
    assert current.check(p, "x", "{}") == "stale"
