import asyncio
import sqlite3
from contextlib import closing

import pytest

from hopbraid.cli import main
from hopbraid.demo.studio import clarify, investigate
from hopbraid.demo.world import GOALS
from hopbraid.runtime.journal import playback
from hopbraid.runtime.snapshot import snapshot


def test_recover_waiting_and_finished_without_mutating_original(tmp_path):
    live, copy, new = (tmp_path / name for name in ["live", "backup", "restored"])
    rows = asyncio.run(investigate(live, GOALS[0], "D"))
    run = rows[0]["event"]["run_id"]
    assert main(["--db", str(live), "backup", str(copy)]) == 0
    assert copy.stat().st_mode & 0o077 == 0
    assert main(["--db", str(new), "restore", str(copy)]) == 0
    assert main(["--db", str(new), "replay", run]) == 0
    assert playback(new, run) == rows
    after = clarify(new, run, 5, actor="local", readers=frozenset({"local"}))
    assert after[-1]["event"]["kind"] == "finished"
    assert playback(live, run) == playback(copy, run) == rows
    asyncio.run(investigate(new, GOALS[0], "C"))
    assert snapshot(new, tmp_path / "second") == 2
    with pytest.raises(FileExistsError):
        snapshot(new, live)


def test_no_partial_destination_on_corruption(tmp_path):
    live = tmp_path / "live"
    asyncio.run(investigate(live, GOALS[0], "D"))
    with closing(sqlite3.connect(live)) as db, db:
        db.execute("UPDATE demo_events SET payload='{}' WHERE seq=1")
    with pytest.raises(ValueError):
        snapshot(live, tmp_path / "copy")
    assert not (tmp_path / "copy").exists()


def test_raw_query_is_absent_from_index_backup_replay_and_cli(tmp_path, capsys):
    from hopbraid.demo.studio import recent
    from hopbraid.runtime.journal import encode

    marker = "SYNTHETIC-PRIVATE-MARKER"
    db = tmp_path / "local"
    copy = tmp_path / "copy"
    rows = asyncio.run(investigate(db, GOALS[0] + " " + marker, "C"))
    run = rows[0]["event"]["run_id"]
    assert snapshot(db, copy) == 1
    assert marker.encode() not in db.read_bytes() + copy.read_bytes()
    assert marker not in encode({"index": recent(copy), "replay": playback(copy, run)})
    assert main(["--db", str(copy), "--json", "replay", run]) == 0
    assert marker not in capsys.readouterr().out


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE pending SET sequence=sequence+1",
        "UPDATE pending SET snapshot='{}'",
        "DELETE FROM decisions",
        "DELETE FROM run_budget",
        "UPDATE intents SET active=1",
        "DELETE FROM intents",
        "DELETE FROM effect_events WHERE state='dispatching'",
        "UPDATE effect_events SET receipt='{}' WHERE state='confirmed'",
        "UPDATE local_followups SET body='{}'",
    ],
)
def test_corrupt_effect_is_never_published(tmp_path, sql):
    from hopbraid.demo.followup import review

    live = tmp_path / "live"
    run = asyncio.run(investigate(live, GOALS[0], "C"))[0]["event"]["run_id"]
    key = review(live, run, "prepare")["request"]
    review(live, run, "approved", key)
    assert review(live, run, "dispatch", key)["state"] == "confirmed"
    backup = tmp_path / "backup"
    assert snapshot(live, backup) == 1
    with closing(sqlite3.connect(backup)) as db, db:
        assert db.execute(sql).rowcount == 1
    with pytest.raises(ValueError):
        snapshot(backup, tmp_path / "restore")
    assert not (tmp_path / "restore").exists()


def test_restore_unknown_outcome_requires_lookup(tmp_path, monkeypatch):
    from hopbraid.demo import followup

    live, restored = tmp_path / "live", tmp_path / "restored"
    run = asyncio.run(investigate(live, GOALS[0], "C"))[0]["event"]["run_id"]
    key = followup.review(live, run, "prepare")["request"]
    followup.review(live, run, "approved", key)
    receive = followup.receiver

    def interrupt(path, token, body=None):
        assert path == live
        assert receive(path, token, body)
        raise TimeoutError

    with monkeypatch.context() as m:
        m.setattr(followup, "receiver", interrupt)
        with pytest.raises(TimeoutError):
            followup.review(live, run, "dispatch", key)
        assert snapshot(live, restored) == 1
        with pytest.raises(ValueError):
            followup.review(restored, run, "dispatch", key)
    assert followup.review(restored, run, "reconcile", key)["state"] == "confirmed"
    assert followup.review(live, run, "prepare")["state"] == "dispatching"
