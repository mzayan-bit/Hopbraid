import asyncio
from dataclasses import replace

import pytest

from hopbraid.demo.studio import investigate
from hopbraid.demo.world import GOALS
from hopbraid.runtime.journal import playback
from hopbraid.runtime.planning import STRATEGIES


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_branch(tmp_path, strategy, approved):
    db = tmp_path / "runs.db"

    def run(**opts):
        return asyncio.run(investigate(db, GOALS[0], "C", strategy=strategy, **opts))

    original = run(pause=True)
    parent = original[0]["event"]["run_id"]
    for policy in ("immediate", "targeted"):
        child = run(parent=parent, policy=policy)
        assert child[1]["data"]["reused"] == ["logs", "source"]
        assert child[-1]["event"]["kind"] == ("waiting" if policy == "immediate" else "finished")
        assert playback(db, parent) == original
        assert sum(r["event"]["step"] == "logs" for r in child) == 1
    from hopbraid.contracts.workflow import Plan
    from hopbraid.runtime.journal import encode

    revised = Plan.model_validate_json(encode(child[1]["data"]["snapshot"]))
    assert revised.parent == original[-1]["event"]["plan_id"]
    store, _, current = approved
    previous = current.snapshot.model_copy(update={"sequence": 8, "plan_id": revised.parent})
    key = store.suspend(previous)
    store.decide("test", key, actor="reviewer", reviewers=current.reviewers, outcome="approved")
    current = replace(current, snapshot=previous)
    stale = replace(
        current, snapshot=current.snapshot.model_copy(update={"plan_id": revised.plan_id})
    )
    store.dispatch("test", key, stale, {}, None)
    assert store.history("test", key)[-1]["state"] == "stale"


def test_local_repair_rechecks_consumers(tmp_path):
    rows = asyncio.run(investigate(tmp_path / "studio.db", GOALS[0], "C", strategy="hybrid"))
    stages = [r for r in rows if r["event"]["kind"] == "revised"]
    assert len(stages) == 2
    assert set(stages[1]["data"]["diff"]["invalidated"]) == {"read", "resolve", "report"}
    assert "logs" in stages[1]["data"]["reused"]
    assert rows[-1]["data"]["findings"]["read"]["issue"]["number"] == 5


def test_fresh_run_is_independent_and_requires_current_access(tmp_path, monkeypatch):
    from hopbraid.demo.studio import Ineligible
    from hopbraid.demo.world import Service
    from hopbraid.runtime.journal import digest, encode

    db = tmp_path / "fresh.db"
    original = asyncio.run(investigate(db, GOALS[0], "C", strategy="incremental"))
    run = original[0]["event"]["run_id"]
    calls = []
    read = Service.read

    def watch(self, number):
        calls.append(number)
        return read(self, number)

    monkeypatch.setattr(Service, "read", watch)
    with pytest.raises(Ineligible, match="paused after source"):
        asyncio.run(investigate(db, "", "", parent=run))
    with pytest.raises(PermissionError):
        asyncio.run(investigate(db, "", "", fresh=run, authority=frozenset))
    assert not calls
    child = asyncio.run(investigate(db, "", "", fresh=run))
    assert child[0]["event"]["run_id"] != run
    config = child[0]["data"]
    assert config["source_digest"] == digest(encode({"history": original}))
    assert config["fresh_from"] == run and config["strategy"] == "incremental"
    assert child[1]["data"]["reused"] == []
    assert child[-1]["event"]["kind"] == "finished" and calls == [5]
    assert playback(db, run) == original and calls == [5]


def test_source_prefix_survives_later_answer(tmp_path):
    from hopbraid.demo.studio import clarify, recent, source_history

    db = tmp_path / "journal.db"
    assert recent(db) == []
    paused = asyncio.run(investigate(db, GOALS[0], "D"))
    run = paused[0]["event"]["run_id"]
    fresh = asyncio.run(investigate(db, "", "", fresh=run))
    child = fresh[0]["event"]["run_id"]
    clarify(db, run, 5, actor="local", readers=frozenset({"local"}))
    assert source_history(db, child) == paused
    assert [(r["run"], r["state"]) for r in recent(db)] == [(child, "waiting"), (run, "finished")]


def test_studio_history_scope_and_zero_dispatch(tmp_path, monkeypatch):
    import sqlite3
    from contextlib import closing

    from hopbraid.demo import gateway, studio
    from hopbraid.runtime.journal import digest, encode

    db = tmp_path / "runs.db"
    rows = asyncio.run(investigate(db, GOALS[0], "C", pause=True))
    run = rows[0]["event"]["run_id"]
    before = digest(encode({"history": rows}))
    child = asyncio.run(investigate(db, "", "", parent=run, strategy="incremental"))

    def forbidden(*args, **kwargs):
        pytest.fail("dispatch during historical inspection")

    for name in ("fixture", "interpret", "gather", "locate"):
        monkeypatch.setattr(studio, name, forbidden)
    monkeypatch.setattr(gateway, "request", forbidden)
    assert digest(encode({"history": studio.studio_history(db, run)})) == before
    assert studio.source_history(db, child[0]["event"]["run_id"]) == rows
    assert len(studio.recent(db)) == 2
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute(
            "UPDATE demo_events SET event=json_set(event,'$.workspace','foreign') WHERE run=?",
            (run,),
        )
    with pytest.raises(PermissionError):
        studio.studio_history(db, run)
    with pytest.raises(PermissionError):
        studio.source_history(db, child[0]["event"]["run_id"])
    assert all(entry["run"] != run for entry in studio.recent(db))


def test_stale_checkpoint_refuses_reuse_even_with_matching_payload_digest(tmp_path):
    import sqlite3
    from contextlib import closing

    from hopbraid.demo.studio import Ineligible
    from hopbraid.runtime.journal import digest, encode

    db = tmp_path / "stale.db"
    rows = asyncio.run(investigate(db, GOALS[0], "C", pause=True))
    old = next(row for row in rows if row["event"]["step"] == "source")
    old["data"]["result"]["reference"] = 999
    raw = encode(old["data"])
    old["event"]["evidence"] = [digest(raw)]
    run = old["event"]["run_id"]
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute(
            "UPDATE demo_events SET payload=?,event=? WHERE run=? AND seq=?",
            (raw, encode(old["event"]), run, old["event"]["sequence"]),
        )
    with pytest.raises(Ineligible, match="evidence changed"):
        asyncio.run(investigate(db, "", "", parent=run))
