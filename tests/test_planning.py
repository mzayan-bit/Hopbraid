import asyncio
from dataclasses import replace

import pytest

from hopbraid.demo.studio import investigate
from hopbraid.demo.world import GOALS
from hopbraid.runtime.journal import playback
from hopbraid.runtime.planning import STRATEGIES


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_branch(tmp_path, strategy, approved):
    db = tmp_path / "runs.db"

    def run(**opts):
        return asyncio.run(investigate(db, GOALS[0], "C", strategy=strategy, **opts))

    original = run(pause=True)
    parent = original[0]["event"]["run_id"]
    for policy in ("immediate", "targeted"):
        child = run(parent=parent, policy=policy)
        assert child[1]["data"]["reused"] == ["logs", "source"]
        assert child[-1]["event"]["kind"] == ("waiting" if policy == "immediate" else "finished")
        assert playback(db, parent) == original
        assert sum(r["event"]["step"] == "logs" for r in child) == 1
    from hopbraid.contracts.workflow import Plan
    from hopbraid.runtime.journal import encode

    revised = Plan.model_validate_json(encode(child[1]["data"]["snapshot"]))
    assert revised.parent == original[-1]["event"]["plan_id"]
    store, _, current = approved
    previous = current.snapshot.model_copy(update={"sequence": 8, "plan_id": revised.parent})
    key = store.suspend(previous)
    store.decide("test", key, actor="reviewer", reviewers=current.reviewers, outcome="approved")
    current = replace(current, snapshot=previous)
    stale = replace(
        current, snapshot=current.snapshot.model_copy(update={"plan_id": revised.plan_id})
    )
    store.dispatch("test", key, stale, {}, None)
    assert store.history("test", key)[-1]["state"] == "stale"


def test_local_repair_rechecks_consumers(tmp_path):
    rows = asyncio.run(investigate(tmp_path / "studio.db", GOALS[0], "C", strategy="hybrid"))
    stages = [r for r in rows if r["event"]["kind"] == "revised"]
    assert len(stages) == 2
    assert set(stages[1]["data"]["diff"]["invalidated"]) == {"read", "resolve", "report"}
    assert "logs" in stages[1]["data"]["reused"]
    assert rows[-1]["data"]["findings"]["read"]["issue"]["number"] == 5
