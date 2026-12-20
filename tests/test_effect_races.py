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
