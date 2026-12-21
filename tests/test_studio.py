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


def test_conflict_keeps_sources_and_blocks_read(tmp_path, monkeypatch):
    from hopbraid.demo import studio
    from hopbraid.demo.world import Service, fixture

    service = fixture("1C")
    service.revisions["demo-r7"] = 46
    monkeypatch.setattr(studio, "fixture", lambda _: service)

    def forbidden(*_):
        raise AssertionError("unsupported read")

    monkeypatch.setattr(Service, "read", forbidden)
    rows = asyncio.run(investigate(tmp_path / "runs.db", GOALS[0], "C"))
    nodes = {r["event"]["step"]: r["data"] for r in rows}
    resolution = nodes["resolve"]["resolution"]
    assert resolution["binding"]["selected"] is None
    assert nodes["read"]["status"] == "blocked" and nodes["logs"]["status"] == "completed"
    assert nodes["outcome"]["requirement"]["scope"] == "project-42"
    assert {o["value"] for o in resolution["observations"]} == {5, 46}
    for obs in resolution["observations"]:
        source = obs["source"]
        idx = int(source["call_id"].split("-")[1]) - 1
        assert rows[idx]["event"]["evidence"] == [source["payload_digest"]]


def test_proposal_never_creates_pending_work(tmp_path, monkeypatch):
    import pytest

    from hopbraid.demo import studio

    def unexpected(*args, **kwargs):
        pytest.fail("proposal attempted outbound transfer")

    monkeypatch.setattr(studio.Policy, "send", unexpected)
    for v in "ABCD":
        rows = asyncio.run(investigate(tmp_path / "lab.db", GOALS[0], v, mode="proposal"))
        assert rows[-1]["event"]["kind"] == "finished"
        assert all(r["event"]["kind"] != "waiting" for r in rows)
        final = rows[-1]["data"]
        assert final["status"] == "proposed" and final["recommendation"]
        assert "logs" in final["findings"]
        assert ("report" in final["findings"]) == (v != "D")
    with pytest.raises(ValueError):
        asyncio.run(investigate(tmp_path / "lab.db", GOALS[0], "B", mode="auto"))


def test_targeted_answer_once(tmp_path):
    import pytest

    from hopbraid.demo.studio import clarify
    from hopbraid.runtime.journal import playback

    db = tmp_path / "run.db"
    rows = asyncio.run(investigate(db, GOALS[0], "D"))
    run = rows[0]["event"]["run_id"]
    with pytest.raises(PermissionError):
        clarify(db, run, 5, actor="guest", readers=frozenset())
    with pytest.raises(ValueError):
        clarify(db, run, 111, actor="user", readers=frozenset({"user"}))
    assert playback(db, run) == rows
    after = clarify(db, run, 5, actor="user", readers=frozenset({"user"}))
    assert after[:-3] == rows and after[-1]["data"]["assisted"]
    assert after[-2]["data"]["arguments"] == {"number": 5}
    with pytest.raises(ValueError):
        clarify(db, run, 46, actor="user", readers=frozenset({"user"}))
