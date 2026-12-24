import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier

import pytest

from hopbraid.demo.followup import review
from hopbraid.demo.studio import Ineligible, investigate
from hopbraid.demo.world import GOALS
from hopbraid.runtime.budget import Budget
from hopbraid.runtime.effects import Receipt
from hopbraid.runtime.journal import digest, playback


def test_atomic_calls_and_tokens(tmp_path):
    b = Budget(tmp_path / "ledger", "demo", "shared").start(50, 45)
    with ThreadPoolExecutor(10) as workers:
        assert sum(workers.map(lambda _: b.claim("demo", tokens=3), range(90))) == 15
    assert b.start(999, 999).balance() == (35, 0)
    with pytest.raises(PermissionError):
        b.claim("other")
    with pytest.raises(ValueError):
        b.claim("demo", tokens=-1)


def test_two_approvals_compete_with_prior_read(approved):
    store, key, current = approved
    budget = Budget(store.path, "test", current.snapshot.run_id)
    assert budget.claim("test")
    other = current.snapshot.model_copy(
        update={"branch": "other", "target": "other", "sequence": 5}
    )
    key2 = store.suspend(other)
    store.decide("test", key2, actor="reviewer", reviewers=current.reviewers, outcome="approved")
    barrier = Barrier(2)
    sent = []

    def send(token, raw):
        sent.append(token)
        return Receipt(operation_key=token, arguments_digest=digest(raw), provider_id="result")

    def dispatch(item):
        k, c = item
        barrier.wait(timeout=5)
        store.dispatch("test", k, c, {}, send)
        return store.history("test", k)[-1]["state"]

    with ThreadPoolExecutor(2) as workers:
        assert set(
            workers.map(dispatch, [(key, current), (key2, replace(current, snapshot=other))])
        ) == {"confirmed", "exhausted"}
    assert len(sent) == 1 and budget.balance() == (0, 80)


def run_case(path, **options):
    return asyncio.run(investigate(path, GOALS[0], "C", **options))[0]["event"]["run_id"]


def test_integrated_recovery(tmp_path, monkeypatch):
    from hopbraid.demo import followup

    path = tmp_path / "local"
    run = run_case(path)
    rows = playback(path, run)
    proposal = review(path, run, "prepare")
    key = proposal["request"]
    assert review(path, run, "prepare") == proposal
    with pytest.raises(PermissionError):
        review(path, run, "approved", key, reviewers=frozenset())
    assert review(path, run, "approved", key)["state"] == "approved"
    send = followup.receiver

    def interrupt(*args):
        assert send(*args)
        raise TimeoutError

    with monkeypatch.context() as m:
        m.setattr(followup, "receiver", interrupt)
        with pytest.raises(TimeoutError):
            review(path, run, "dispatch", key)
    assert review(path, run, "prepare")["state"] == "dispatching"
    with pytest.raises(ValueError):
        review(path, run, "dispatch", key)
    result = review(path, run, "reconcile", key)
    assert result["state"] == "confirmed" and result["remaining"] == proposal["remaining"] - 1
    assert playback(path, run) == rows
    with pytest.raises(Ineligible):
        review(path, run_case(path, fresh=run), "prepare")


@pytest.mark.parametrize(
    ("action", "expected"),
    [("rejected", "rejected"), ("cancel", "cancelled"), ("approved", "denied")],
)
def test_negative_review_paths(tmp_path, action, expected):
    path = tmp_path / "local"
    run = run_case(path)
    key = review(path, run, "prepare")["request"]
    result = review(path, run, action, key)
    if action == "approved":
        result = review(path, run, "dispatch", key, writers=frozenset())
    assert result["state"] == expected


def test_read_limit_and_proposal_only(tmp_path):
    path = tmp_path / "local"
    run = run_case(path, call_limit=1)
    assert Budget(path, "demo", run).balance() == (0, 0)
    assert any(row["data"].get("reason") == "call budget exhausted" for row in playback(path, run))
    with pytest.raises(Ineligible):
        review(path, run_case(path, mode="proposal"), "prepare")


def test_revalidation_after_snapshot_restore(tmp_path, monkeypatch):
    from hopbraid.demo import followup
    from hopbraid.runtime.snapshot import snapshot

    db = tmp_path / "studio"
    restored = tmp_path / "restored"
    run = run_case(db)
    key = review(db, run, "prepare")["request"]
    approved = review(db, run, "approved", key)
    snapshot(db, restored)
    with monkeypatch.context() as m:
        m.setattr(followup, "REVISION", digest("replacement"))
        result = review(restored, run, "dispatch", key)
        assert result["state"] == "stale" and result["remaining"] == approved["remaining"]
    assert review(db, run, "prepare") == approved


def test_checkpoint_inherits_remaining_limit(tmp_path):
    db = tmp_path / "studio"
    parent = run_case(db, pause=True, call_limit=3)
    child = run_case(db, parent=parent, call_limit=12)
    rows = playback(db, child)
    assert rows[0]["data"]["call_limit"] == 1
    assert rows[1]["data"]["reused"] == ["logs", "source"]
    assert Budget(db, "demo", child).balance() == (0, 0)
