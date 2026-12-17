import sqlite3

import pytest

from hopbraid.runtime.journal import Journal, playback


def test_history(tmp_path):
    db = tmp_path / "runs.db"
    log = Journal(db, {"goal": "demo"})
    log.append("finished", "report", {"citation": 1})
    assert playback(db, log.run)[1]["data"] == {"citation": 1}
    with pytest.raises(ValueError):
        log.append("observed", "read", {})
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE demo_events SET payload='{}' WHERE seq=2")
    with pytest.raises(ValueError):
        playback(db, log.run)
