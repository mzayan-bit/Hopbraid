import pytest

from hopbraid.contracts.capability import Capability
from hopbraid.retrieval.catalog import Snapshot, validate_query


def test_frozen_authorized_metadata():
    t = Capability(
        workspace="demo",
        schema_version="1",
        source="python",
        provider="svc",
        operation="read",
        description="read issue",
        contract_digest="a" * 64,
        inputs=(),
        permissions=("demo.read",),
    )
    other = t.model_copy(update={"operation": "private", "permissions": ("admin",)})
    assert Snapshot.authorized([other, t], "demo", frozenset({"demo.read"})).tools == (t,)
    assert Snapshot((t, other)).digest == Snapshot((other, t)).digest
    with pytest.raises(ValueError):
        Snapshot((t, t))
    with pytest.raises(ValueError):
        validate_query("é" * 1025)
