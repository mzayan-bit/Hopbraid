from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier

import pytest

from hopbraid.runtime.effects import Effects


def cancel(store, key):
    return store.cancel("test", key, actor="op", operators={"op"})


def test_cancel_before_approval(tmp_path, pending):
    store = Effects(tmp_path / "new.db")
    key = store.suspend(pending)
    with pytest.raises(PermissionError):
        store.cancel("test", key, actor="op", operators=set())
    assert cancel(store, key) == "cancelled"
    with pytest.raises(ValueError):
        store.decide("test", key, actor="a", reviewers={"a"}, outcome="approved")
    assert not store.waiting("test")


def test_cancel_vs_dispatch(approved):
    store, key, current = approved
    barrier = Barrier(3)
    sends = []

    def send(*args):
        sends.append(args)
        raise TimeoutError

    def worker(i):
        barrier.wait(timeout=5)
        if i == 0:
            return cancel(store, key)
        try:
            store.dispatch("test", key, current, {}, send)
        except (ValueError, TimeoutError):
            return None

    with ThreadPoolExecutor(3) as pool:
        outcome, *_ = pool.map(worker, range(3))
    assert len(sends) == {"cancelled": 0, "cancel_requested": 1}[outcome]
    assert store.history("test", key)[-1]["state"] == outcome


def test_approved_then_cancelled(approved):
    store, key, current = approved
    assert cancel(store, key) == "cancelled"
    with pytest.raises(ValueError):
        store.dispatch("test", key, current, {}, None)


def test_approved_then_expired(approved, monkeypatch):
    store, key, current = approved

    class Future(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(9999, 2, 1, tzinfo=UTC)

    monkeypatch.setattr("hopbraid.runtime.effects.datetime", Future)
    assert store.dispatch("test", key, current, {}, None) is None
    assert store.history("test", key)[-1]["state"] == "expired"


def test_superseded_snapshot_and_key_reuse(approved):
    from dataclasses import replace

    from hopbraid.runtime.effects import Receipt
    from hopbraid.runtime.journal import digest

    store, key, current = approved

    def renew(sequence):
        newer = current.snapshot.model_copy(update={"sequence": sequence, "target": "project-55"})
        request = store.suspend(newer)
        store.decide(
            "test", request, actor="reviewer", reviewers=current.reviewers, outcome="approved"
        )
        return request, replace(current, snapshot=newer)

    key2, current2 = renew(5)
    store.dispatch("test", key, current, {}, None)
    assert store.history("test", key)[-1]["state"] == "superseded"
    assert (
        store.dispatch(
            "test",
            key2,
            current2,
            {},
            lambda t, b: Receipt(operation_key=t, arguments_digest=digest(b), provider_id="one"),
        )
        == "confirmed"
    )
    key3, current3 = renew(6)
    store.dispatch("test", key3, current3, {}, None)
    assert store.history("test", key3)[-1]["state"] == "reserved"


def test_conflicting_target_waits_for_reconciliation(approved):
    from dataclasses import replace

    from hopbraid.runtime.effects import Receipt

    store, key, current = approved
    other = current.snapshot.model_copy(update={"run_id": "run2"})
    key2 = store.suspend(other)
    store.decide("test", key2, actor="reviewer", reviewers=current.reviewers, outcome="approved")

    def receipt(token):
        return Receipt(
            operation_key=token, arguments_digest=other.arguments_digest, provider_id="one"
        )

    assert store.dispatch("test", key, current, {}, lambda *_: None) == "review"
    with pytest.raises(BlockingIOError):
        store.dispatch("test", key2, replace(current, snapshot=other), {}, None)
    assert (
        store.reconcile("test", key, actor="worker", operators=current.writers, lookup=receipt)
        == "confirmed"
    )
    assert (
        store.dispatch("test", key2, replace(current, snapshot=other), {}, lambda t, _: receipt(t))
        == "confirmed"
    )
