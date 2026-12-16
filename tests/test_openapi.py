import asyncio

import pytest

from hopbraid.adapters import openapi
from hopbraid.adapters.registry import Registry

PATH = "/project/{project}"
ARGS = {"workspace": "lab", "permission": "read", "port": 1234, "provider": "demo", "path": PATH}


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
