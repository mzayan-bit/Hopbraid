import pytest

from hopbraid.contracts.workflow import Plan, Step
from hopbraid.runtime.revisions import compare, revise

BASE = {"workspace": "lab", "schema_version": "1"}


def step(key, parents=(), version="a"):
    return Step(**BASE, key=key, requires=parents, capability_revision=version * 64)


def original():
    return Plan(
        **BASE,
        definition_id="a" * 64,
        catalog_digest="b" * 64,
        reason="initial",
        steps=(
            step("logs"),
            step("lookup"),
            step("read", ("lookup",)),
            step("report", ("logs", "read")),
        ),
    )


def test_branch_invalidation():
    p = original()
    q = revise(p, (p.steps[0], step("lookup", version="b"), *p.steps[2:]), "replace lookup")
    delta = compare(p, q)
    assert delta.retained == ("logs",) and delta.changed == ("lookup",)
    assert delta.invalidated == ("lookup", "read", "report")
    with pytest.raises(ValueError):
        compare(q, p)
    with pytest.raises(ValueError):
        revise(p, p.steps[2:], "broken")
