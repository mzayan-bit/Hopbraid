import pytest
from pydantic import ValidationError

from hopbraid.contracts.workflow import Definition, Plan, Step

BASE = {"schema_version": "1", "workspace": "demo"}
GOAL = Definition(
    **BASE,
    goal="Find issue",
    editor="tester",
    retrieval="bm25",
    model="local",
    max_calls=4,
    max_tokens=800,
)
ARGS = {**BASE, "definition_id": GOAL.version_id, "catalog_digest": "c" * 64, "reason": "initial"}
READ = Step(**BASE, key="read", capability_revision="e" * 64)
LINK = Step(**BASE, key="link", requires=("read",), missing=("local identifier",))


def test_plan_lineage():
    first = Plan(**ARGS, steps=(READ, LINK))
    next_plan = Plan(**ARGS, steps=(READ,), parent=first.plan_id)
    assert first.plan_id != next_plan.plan_id
    assert Plan.model_validate_json(first.canonical()) == first
    assert first.definition_id == next_plan.definition_id
    assert first.steps[1].missing


@pytest.mark.parametrize(
    "steps", [(), (LINK,), (READ, READ), (READ.model_copy(update={"requires": ("link",)}), LINK)]
)
def test_invalid_graph(steps):
    with pytest.raises(ValidationError):
        Plan(**ARGS, steps=steps)
