"""Durable per-run reservations. Dispatch attempts spend calls even on timeout."""

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path


def ensure_table(db):
    db.execute("""CREATE TABLE IF NOT EXISTS run_budget(
        workspace TEXT NOT NULL,run TEXT NOT NULL,calls INTEGER NOT NULL CHECK(calls>=0),
        tokens INTEGER NOT NULL CHECK(tokens>=0), PRIMARY KEY(workspace,run))""")


def initialize(db, workspace, run, calls, tokens):
    if any(type(x) is not int or not 0 <= x < 2**63 for x in (calls, tokens)):
        raise ValueError("invalid allowance")
    ensure_table(db)
    db.execute(
        "INSERT INTO run_budget VALUES(?,?,?,?) ON CONFLICT DO NOTHING",
        (workspace, run, calls, tokens),
    )


def reserve(db, workspace, run, tokens=0):
    if type(tokens) is not int or not 0 <= tokens < 2**63:
        raise ValueError("invalid token reservation")
    return db.execute(
        """UPDATE run_budget SET calls=calls-1,tokens=tokens-?
        WHERE workspace=? AND run=? AND calls>=1 AND tokens>=? RETURNING calls,tokens""",
        (tokens, workspace, run, tokens),
    ).fetchone()


@dataclass(frozen=True)
class Budget:
    path: Path
    workspace: str
    run: str

    def start(self, calls: int, tokens: int = 0):
        with closing(sqlite3.connect(self.path)) as db, db:
            initialize(db, self.workspace, self.run, calls, tokens)
        return self

    def balance(self):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                "SELECT calls,tokens FROM run_budget WHERE workspace=? AND run=?",
                (self.workspace, self.run),
            ).fetchone()
        if row is None:
            raise LookupError("missing budget")
        return row

    def claim(self, workspace: str, *, tokens: int = 0):
        if workspace != self.workspace:
            raise PermissionError("budget scope mismatch")
        with closing(sqlite3.connect(self.path)) as db, db:
            return reserve(db, workspace, self.run, tokens) is not None
