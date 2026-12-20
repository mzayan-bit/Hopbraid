from dataclasses import replace

import pytest


def test_consume_intent_before_adapter(approved):
    store, key, current = approved
    sent = []

    def send(token, body):
        assert store.history("test", key)[-1]["state"] == "dispatching"
        sent.append(body)
        raise TimeoutError

    with pytest.raises(TimeoutError):
        store.dispatch("test", key, current, {}, send)
    with pytest.raises(ValueError):
        store.dispatch("test", key, current, {}, send)
    assert sent == ["{}"]


def test_stale_approval_is_spent(approved):
    store, key, current = approved

    def no(*_):
        pytest.fail("unexpected send")

    store.dispatch("test", key, current, {"new": 1}, no)
    assert store.history("test", key)[-1]["state"] == "stale"
    with pytest.raises(ValueError):
        store.dispatch("test", key, current, {}, no)


def test_revoked_reviewer(approved):
    store, key, current = approved
    store.dispatch("test", key, replace(current, reviewers=frozenset()), {}, None)
    assert store.history("test", key)[-1]["state"] == "denied"
