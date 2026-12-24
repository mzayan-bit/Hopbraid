"""Independent local integration case using import namespaces and distribution metadata."""

import asyncio
from importlib.metadata import packages_distributions, version

import pytest

from hopbraid.adapters.python import python_read
from hopbraid.adapters.registry import Registry
from hopbraid.managed import annotate, investigate
from hopbraid.runtime.budget import Budget
from hopbraid.sdk import LOCAL


def test_distribution_lookup_across_namespaces(tmp_path):
    seen = []

    def select_import():
        seen.append("select")
        return {"module": "_pytest"}

    def find_distribution(module: str):
        seen.append(module)
        # Never guess when an import namespace has multiple owners.
        (owner,) = packages_distributions()[module]
        return {"distribution": owner}

    def installed_version(distribution: str):
        seen.append(distribution)
        return {"version": version(distribution)}

    registry = Registry("demo")
    for fn, argument, output in [
        (select_import, None, "module"),
        (find_distribution, "module", "distribution"),
        (installed_version, "distribution", "version"),
    ]:
        schema = {
            "type": "object",
            "properties": {output: {"type": "string"}},
            "required": [output],
        }
        tool = python_read(
            fn,
            workspace="demo",
            provider="metadata",
            permission="demo.read",
            version="1",
            outputs=schema,
        )
        claims = {("outputs", output): ("package", output, "installed")}
        if argument:
            claims["inputs", argument] = ("package", argument, "installed")
        cap = registry.register(annotate(tool, claims))
    budget = Budget(tmp_path / "run.db", "demo", "packages").start(3)

    async def run():
        return await investigate(
            registry,
            lambda: LOCAL,
            "Version of the distribution owning this module",
            cap.outputs[0],
            budget=budget,
        )

    result = asyncio.run(run())
    assert result.value == pytest.__version__
    assert seen == ["select", "_pytest", "pytest"]
    assert result.evidence[-1]["sources"] == {"distribution": ["step-2.distribution"]}
    with pytest.raises(RuntimeError, match="budget exhausted"):
        asyncio.run(run())
    assert len(seen) == 3
