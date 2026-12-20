"""Durable effect journal. No network call is made inside a write transaction."""

import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime

from hopbraid.runtime.checkpoints import Checkpoints
from hopbraid.runtime.journal import encode
from hopbraid.runtime.revalidate import Current, operation_key


class Effects(Checkpoints):
    def __init__(self, path):
        super().__init__(path)
        with closing(sqlite3.connect(path)) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS effect_events(
                  seq INTEGER PRIMARY KEY, request_id TEXT NOT NULL,
                  actor TEXT NOT NULL, state TEXT NOT NULL, recorded_at TEXT NOT NULL,
                  receipt TEXT);
                CREATE INDEX IF NOT EXISTS effect_order ON effect_events(request_id,seq);
                CREATE TABLE IF NOT EXISTS intents(
                  operation_key TEXT PRIMARY KEY, request_id TEXT UNIQUE NOT NULL,
                  workspace TEXT NOT NULL,target TEXT NOT NULL, remaining_calls INTEGER NOT NULL,
                  active INTEGER NOT NULL DEFAULT 1);
                CREATE UNIQUE INDEX IF NOT EXISTS active_resource ON intents(workspace,target)
                  WHERE active=1;
            """)

    @contextmanager
    def _locked(self, workspace, key):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            p = self.restore(workspace, key)
            last = db.execute(
                "SELECT state FROM effect_events WHERE request_id=? ORDER BY seq DESC LIMIT 1",
                (key,),
            ).fetchone()
            yield db, p, last[0] if last else None

    @staticmethod
    def _event(db, key, actor, state, receipt=None):
        db.execute(
            "INSERT INTO effect_events(request_id,actor,state,recorded_at,receipt) VALUES(?,?,?,?,?)",
            (key, actor, state, datetime.now(UTC).isoformat(), receipt),
        )

    def history(self, workspace, key):
        self.restore(workspace, key)
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return [
                dict(row)
                for row in db.execute(
                    "SELECT * FROM effect_events WHERE request_id=? ORDER BY seq", (key,)
                )
            ]

    def _claim(self, workspace, key, current: Current, body: str):
        with self._locked(workspace, key) as (db, p, last):
            review = db.execute(
                "SELECT actor,outcome FROM decisions WHERE request_id=?", (key,)
            ).fetchone()
            if not review or review[1] != "approved":
                raise PermissionError("approval required")
            if last:
                raise ValueError("already consumed")
            state = current.check(p, review[0], body)
            if p.expires_at <= datetime.now(UTC):
                state = "expired"
            if state != "ready":
                self._event(db, key, current.actor, state)
                return None
            token = operation_key(p)
            db.execute(
                "INSERT INTO intents(operation_key,request_id,workspace,target,remaining_calls) VALUES(?,?,?,?,?)",
                (token, key, workspace, p.target, p.remaining_calls - 1),
            )
            self._event(db, key, current.actor, "dispatching")
            return token

    def dispatch(self, workspace, key, current, arguments, send):
        """The host provides a trusted adapter. Unknown outcomes require reconciliation."""
        body = encode(arguments)
        token = self._claim(workspace, key, current, body)
        if token is None:
            return None
        return send(token, body)

    def cancel(self, workspace, key, *, actor, operators):
        """After reservation, cancellation cannot assert the effect was prevented."""
        if not actor.strip() or actor not in operators:
            raise PermissionError("operator required")
        with self._locked(workspace, key) as (db, p, last):
            review = db.execute(
                "SELECT outcome FROM decisions WHERE request_id=?", (key,)
            ).fetchone()
            if last is not None:
                if last not in ("dispatching", "reconciling", "review"):
                    return last
                state = "cancel_requested"
            elif review and review[0] != "approved":
                return review[0]
            else:
                now = datetime.now(UTC)
                state = "expired" if now >= p.expires_at else "cancelled"
                if not review:
                    db.execute(
                        "INSERT INTO decisions VALUES(?,?,?,?)",
                        (key, actor, state, now.isoformat()),
                    )
            self._event(db, key, actor, state)
            return state
