"""Copy a trusted local journal into a new private file. Never replace a live database."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from hopbraid.runtime.journal import playback


def snapshot(source: Path, destination: Path) -> int:
    """Take a consistent SQLite snapshot, validate each run, then publish without clobbering."""
    for suffix in ("", "-wal", "-shm", "-journal"):
        if os.path.lexists(str(destination) + suffix):
            raise FileExistsError("choose a new database path")
    with TemporaryDirectory(dir=destination.parent) as folder:
        staged = Path(folder) / "copy.sqlite"
        staged.touch(mode=0o600)
        with (
            closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as db,
            closing(sqlite3.connect(staged)) as out,
        ):
            db.backup(out)
            if out.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("damaged database")
            runs = out.execute("SELECT DISTINCT run FROM demo_events").fetchall()
        if not runs:
            raise ValueError("no recorded runs")
        for (run,) in runs:
            if not isinstance(run, str) or not playback(staged, run):
                raise ValueError("invalid history")
        os.link(staged, destination)
        return len(runs)
