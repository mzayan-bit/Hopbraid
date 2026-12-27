import asyncio

import pytest

from hopbraid.adapters import openapi
from hopbraid.adapters.registry import Registry
from hopbraid.runtime.egress import Level, Mode, Policy

PATH = "/project/{project}"
ARGS = {
    "policy": Policy(),
    "level": Level.PUBLIC,
    "workspace": "lab",
    "permission": "read",
    "port": 1234,
    "provider": "demo",
    "path": PATH,
}


def spec():
    params = [
        {"in": "path", "name": "project", "required": True, "schema": {"type": "integer"}},
        {"in": "query", "name": "tag", "schema": {"type": "string"}},
    ]
    op = {
        "operationId": "lookup",
        "parameters": params,
        "responses": {"200": {"content": {"application/json": {}}}},
    }
    return {
        "openapi": "3.1.0",
        "servers": [{"url": "http://127.0.0.1:1234"}],
        "paths": {PATH: {"get": op}},
    }


def test_target_and_absent_schema(monkeypatch):
    registry = Registry("lab")
    cap = registry.register(openapi.local_get(spec(), **ARGS))
    monkeypatch.setattr(openapi, "_get", lambda port, target: {"path": target})
    assert cap.outputs is None
    value = asyncio.run(
        registry.call(
            cap.capability_id,
            cap.revision,
            {"project": 42, "tag": "a+b"},
            grants=frozenset({"read"}),
        )
    )
    assert value == {"path": "/project/42?tag=a%2Bb"}


def test_wrong_port_and_server_override():
    doc = spec()
    with pytest.raises(ValueError):
        openapi.local_get(doc, **(ARGS | {"port": 9999}))
    doc["paths"][PATH]["get"]["servers"] = []
    with pytest.raises(ValueError):
        openapi.local_get(doc, **ARGS)


@pytest.mark.parametrize(
    "mode,level,tag",
    [
        (Mode.OFFLINE, Level.PUBLIC, "public"),
        (Mode.LOCAL, None, "public"),
        (Mode.HYBRID, Level.INTERNAL, "public"),
        (Mode.LOCAL, Level.PUBLIC, "sensitive + 雪"),
        (Mode.HYBRID, Level.PUBLIC, "Authorization: fixture"),
    ],
)
def test_denied_before_socket(monkeypatch, mode, level, tag):
    audit = []
    policy = Policy(mode, audit.append, credentials=lambda: ("sensitive + 雪",))
    monkeypatch.setattr(openapi, "_get", lambda *_: pytest.fail("transport opened"))
    tool = openapi.local_get(spec(), **(ARGS | {"policy": policy, "level": level}))
    with pytest.raises(PermissionError):
        asyncio.run(tool.invoke({"project": 42, "tag": tag}))
    assert [item.decision for item in audit] == ["denied"]
    assert audit[0].purpose == "tool" and audit[0].route == "demo"
    assert "sensitive" not in repr(audit) and "Authorization" not in repr(audit)
