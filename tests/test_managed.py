import asyncio
from dataclasses import replace

import pytest

from hopbraid.adapters.python import python_read
from hopbraid.adapters.registry import Registry
from hopbraid.managed import annotate, investigate
from hopbraid.sdk import LOCAL


def route(calls):
    registry = Registry("demo")

    def source() -> dict:
        calls.append("source")
        return {"ref": 46}

    def lookup(ref: int) -> dict:
        calls.append(ref)
        return {"number": 5}

    def get(number: int) -> dict:
        calls.append(number)
        return {"owner": "example"}

    for fn, field, arg in [
        (source, "ref", None),
        (lookup, "number", "ref"),
        (get, "owner", "number"),
    ]:
        outputs = {
            "type": "object",
            "properties": {field: {"type": "string" if field == "owner" else "integer"}},
            "required": [field],
        }
        tool = python_read(
            fn,
            workspace="demo",
            version="1",
            provider="example",
            permission="demo.read",
            outputs=outputs,
        )
        claims = {("outputs", field): ("issue", field, "project")}
        if arg:
            claims["inputs", arg] = ("issue", arg, "project")
        result = registry.register(annotate(tool, claims))
    return registry, result.outputs[0]


def test_discovered_read_and_grant_revocation():
    calls = []
    registry, target = route(calls)
    with pytest.raises(ValueError):
        asyncio.run(investigate(registry, lambda: LOCAL, "issue owner", target, limit=2))
    assert not calls
    result = asyncio.run(investigate(registry, lambda: LOCAL, "issue owner", target))
    assert calls == ["source", 46, 5] and result.value == "example"
    assert result.evidence[-1]["sources"] == {"number": ["step-2.number"]}
    calls.clear()

    def current():
        return replace(LOCAL, grants=frozenset()) if calls else LOCAL

    with pytest.raises(PermissionError):
        asyncio.run(investigate(registry, current, "issue owner", target))
    assert calls == ["source"]
