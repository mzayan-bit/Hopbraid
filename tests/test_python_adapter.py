import asyncio

import pytest

from hopbraid.adapters.python import python_read
from hopbraid.adapters.registry import Registry

KW = {"workspace": "lab", "provider": "tools", "permission": "lookup", "version": "v1"}


def test_callable():
    def extract(*, revision: str):
        return {"sha": revision}

    registry = Registry("lab")
    cap = registry.register(python_read(extract, **KW))
    assert cap.outputs is None
    assert asyncio.run(
        registry.call(
            cap.capability_id, cap.revision, {"revision": "r7"}, grants=frozenset({"lookup"})
        )
    ) == {"sha": "r7"}


def test_disallow_import_strings_and_missing_annotations():
    for bad in ("module.call", lambda x: x):
        with pytest.raises(ValueError):
            python_read(bad, **KW)
