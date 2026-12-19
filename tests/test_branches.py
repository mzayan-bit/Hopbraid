import asyncio

from hopbraid.contracts.workflow import Plan, Step
from hopbraid.runtime.branches import Read, schedule

BASE = {"workspace": "demo", "schema_version": "1"}


def test_ready_work_continues():
    async def exercise():
        release = asyncio.Event()
        calls = []

        async def slow(deps):
            await release.wait()
            return {}

        async def fast(deps):
            calls.append(deps)
            release.set()
            return {"ok": True}

        steps = tuple(
            Step(**BASE, key=name, requires=parents, capability_revision=rev * 64)
            for name, rev, parents in [
                ("slow", "a", ()),
                ("denied", "b", ()),
                ("child", "c", ("denied",)),
                ("fast", "c", ()),
                ("join", "c", ("slow", "fast")),
            ]
        )
        plan = Plan(
            **BASE, definition_id="a" * 64, catalog_digest="b" * 64, reason="test", steps=steps
        )
        reads = {r * 64: Read("demo", frozenset([r]), slow if r == "a" else fast) for r in "abc"}
        results = await schedule(
            plan, reads, lambda _: frozenset(["a", "c"]), lambda *_: None, timeout=1
        )
        assert results["denied"].status == "denied" and results["child"].status == "blocked"
        assert results["join"].status == "completed" and calls == [
            {},
            {"slow": {}, "fast": {"ok": True}},
        ]

    asyncio.run(exercise())
