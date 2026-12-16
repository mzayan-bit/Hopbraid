import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest

from hopbraid.runtime.checkpoints import Checkpoints, Pending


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


def test_restore_from_new_interpreter(tmp_path, pending):
    path = tmp_path / "lab.db"
    store = Checkpoints(path)
    request = store.suspend(pending)
    assert store.suspend(pending) == request
    code = """from hopbraid.runtime.checkpoints import Checkpoints
import sys
print(Checkpoints(sys.argv[1]).restore('test',sys.argv[2]).canonical())"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", code, str(path), request],
        text=True,
        capture_output=True,
        check=True,
    )
    assert result.stdout.strip() == pending.canonical()
    with pytest.raises(LookupError):
        store.restore("other", request)
    with pytest.raises(sqlite3.IntegrityError):
        store.suspend(pending.model_copy(update={"target": "project-17"}))


def test_tamper_detected(tmp_path, pending):
    path = tmp_path / "lab.db"
    store = Checkpoints(path)
    request = store.suspend(pending)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE pending SET snapshot=replace(snapshot,'project-42','project-20')")
    with pytest.raises(ValueError, match="integrity"):
        store.restore("test", request)


@pytest.mark.parametrize("outcome", ["approved", "rejected", "cancelled"])
def test_decision_does_not_requeue(tmp_path, pending, outcome):
    store = Checkpoints(tmp_path / "reviews.db")
    key = store.suspend(pending)
    assert Checkpoints(store.path).waiting("test") == [pending]
    args = {"actor": "operator", "outcome": outcome}
    with pytest.raises(PermissionError):
        store.decide("test", key, reviewers=frozenset(), **args)
    assert store.decide("test", key, reviewers=frozenset({"operator"}), **args) == outcome
    store.suspend(pending)
    assert Checkpoints(store.path).waiting("test") == []
    assert store.restore("test", key) == pending
    with pytest.raises(ValueError, match="already decided"):
        store.decide("test", key, reviewers=frozenset({"operator"}), **args)


def test_expired_approval(tmp_path, pending):
    from datetime import UTC, datetime

    store = Checkpoints(tmp_path / "reviews.db")
    key = store.suspend(pending.model_copy(update={"expires_at": datetime(2001, 1, 1, tzinfo=UTC)}))
    assert (
        store.decide("test", key, actor="a", reviewers=frozenset({"a"}), outcome="approved")
        == "expired"
    )


def test_concurrent_reviews_record_only_one_decision(tmp_path, pending):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    path = tmp_path / "race.db"
    store = Checkpoints(path)
    key = store.suspend(pending)
    barrier = Barrier(2)

    def submit(choice):
        barrier.wait(timeout=5)
        try:
            return store.decide(
                "test", key, actor="reviewer", reviewers=frozenset({"reviewer"}), outcome=choice
            )
        except ValueError as exc:
            if str(exc) != "already decided":
                raise
            return None

    with ThreadPoolExecutor(max_workers=2) as workers:
        outcomes = list(workers.map(submit, ["approved", "rejected"]))
    assert outcomes.count(None) == 1
    assert not store.waiting("test")
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT outcome FROM decisions").fetchall() == [
            (next(o for o in outcomes if o),)
        ]
