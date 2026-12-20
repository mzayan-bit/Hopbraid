import pytest

from hopbraid.runtime.effects import Effects, Receipt
from hopbraid.runtime.journal import digest


def test_unknown_outcome_never_retries(approved):
    store, key, current = approved
    calls = []

    def lost(token, body):
        calls.append(token)
        raise TimeoutError

    with pytest.raises(TimeoutError):
        store.dispatch("test", key, current, {}, lost)
    store = Effects(store.path)
    assert store.outstanding("test") == [key]
    assert not store.outstanding("foreign")
    assert store.cancel("test", key, actor="op", operators={"op"}) == "cancel_requested"

    def reconcile(lookup):
        return store.reconcile("test", key, actor="op", operators={"op"}, lookup=lookup)

    with pytest.raises(PermissionError):
        store.reconcile("test", key, actor="op", operators=set(), lookup=None)
    assert reconcile(lambda _: None) == "review"
    assert (
        reconcile(
            lambda token: Receipt(operation_key=token, arguments_digest="a" * 64, provider_id="r")
        )
        == "review"
    )
    with pytest.raises(ValueError):
        store.dispatch("test", key, current, {}, lost)
    assert (
        reconcile(
            lambda token: Receipt(
                operation_key=token, arguments_digest=digest("{}"), provider_id="r"
            )
        )
        == "confirmed"
    )
    assert not store.outstanding("test")
    assert reconcile(None) == "confirmed"
    assert len(calls) == 1
    assert [r["state"] for r in store.history("test", key)][-2:] == ["reconciling", "confirmed"]


def test_normal_response(approved):
    store, key, current = approved
    status = store.dispatch(
        "test",
        key,
        current,
        {},
        lambda token, body: Receipt(
            operation_key=token, arguments_digest=digest(body), provider_id="abc"
        ),
    )
    assert status == "confirmed"
    assert store.cancel("test", key, actor="x", operators={"x"}) == "confirmed"
    assert store.history("test", key)[-1]["receipt"]
