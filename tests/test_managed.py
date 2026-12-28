import asyncio
from dataclasses import replace

import pytest

from hopbraid.adapters.python import python_read
from hopbraid.adapters.registry import Registry
from hopbraid.managed import annotate, investigate
from hopbraid.sdk import LOCAL


def route(calls, *, source_permission="demo.read"):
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
            permission=source_permission if fn is source else "demo.read",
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


def test_recorded_routes_identify_same_record_despite_title_collision():
    import json
    from pathlib import Path

    from hopbraid.runtime.journal import digest, encode

    root = Path(__file__).resolve().parents[1] / "research"
    world = json.loads((root / "fixtures/issue-collision.json").read_text())
    report = json.loads((root / "managed-evidence.json").read_text())
    source = world["deployment"]
    (expected,) = [
        r
        for r in world["issues"]
        if r["project"] == source["project"] and r["id"] == source["issue_global_id"]
    ]
    assert len([r for r in world["issues"] if r["title"] == expected["title"]]) > 1
    for key, path in [("primary", ["mcp", "python", "openapi"]), ("mirror", ["mcp", "python"])]:
        route = report[key]
        assert route["citation"] == expected
        assert route["value"] == expected["title"]
        assert [step["capability"].split("/")[1] for step in route["evidence"]] == path
        assert route["evidence"][-1]["output_digest"] == digest(encode(expected))


@pytest.mark.parametrize("after", [1, 3])
def test_withdrawn_source_grant_blocks_reuse_and_final_delivery(after):
    calls = []
    registry, target = route(calls, source_permission="source.read")
    initial = replace(LOCAL, grants=LOCAL.grants | {"source.read"})

    def current():
        return LOCAL if len(calls) >= after else initial

    with pytest.raises(PermissionError, match="authority changed"):
        asyncio.run(investigate(registry, current, "issue owner", target))
    assert calls == ["source", 46, 5][:after]
