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
