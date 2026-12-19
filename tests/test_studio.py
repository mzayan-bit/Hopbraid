import asyncio

from hopbraid.demo.studio import investigate
from hopbraid.demo.world import GOALS


def test_real_source_and_denial(tmp_path):
    for variant in "ABCD":
        rows = asyncio.run(investigate(tmp_path / "runs.db", GOALS[0], variant))
        nodes = {r["event"]["step"]: r["data"] for r in rows}
        assert ("discover" in nodes) == (variant in "CD")
        assert nodes["remote"]["status"] == "denied"
        assert nodes["summary"]["status"] == "blocked"
        assert nodes["logs"]["status"] == "completed"
        if variant == "D":
            assert nodes["resolve"]["missing"] == ["project number"]
            assert nodes["read"]["arguments"] is None
            assert rows[-1]["event"]["kind"] == "waiting"
        else:
            parent, field = nodes["read"]["bindings"]["number"]
            assert nodes[parent]["result"][field] == nodes["read"]["arguments"]["number"]
            assert nodes["report"]["result"]["owner"] == "team-2"
