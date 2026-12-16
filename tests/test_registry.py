import asyncio

import pytest

from hopbraid.adapters.registry import ReadTool, Registry
from hopbraid.adapters.schema import signature


def test_no_dispatch_on_denial_or_invalid_input():
    schema = {"type": "object"}
    sig = signature(
        workspace="lab",
        source="python",
        provider="reader",
        operation="find",
        description="Find",
        inputs=schema,
        outputs=schema,
        permission="read",
        contract={},
    )
    calls = []

    async def run(args):
        calls.append(args)
        return {"unexpected": 1}

    tool = ReadTool(sig, run)
    registry = Registry("lab")
    cap = registry.register(tool)
    grants = frozenset({"read"})
    assert registry.discover(frozenset()) == ()
    assert registry.discover(grants) == (cap,)
    for other in (registry, Registry("different")):
        with pytest.raises(ValueError):
            other.register(tool)
    for revision, args, allowed in [
        (cap.revision, {}, frozenset()),
        ("stale", {}, grants),
        (cap.revision, {"extra": 0}, grants),
    ]:
        with pytest.raises((ValueError, PermissionError)):
            asyncio.run(registry.call(cap.capability_id, revision, args, grants=allowed))
    assert calls == []
    with pytest.raises(ValueError, match="unexpected"):
        asyncio.run(registry.call(cap.capability_id, cap.revision, {}, grants=grants))
    assert calls == [{}]
