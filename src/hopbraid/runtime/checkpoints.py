"""Write-once pending snapshots. Store protected references, not raw tool payloads."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from pydantic import AwareDatetime, NonNegativeInt, PositiveInt

from hopbraid.contracts.base import Digest, Name, Record, Text
from hopbraid.runtime.budget import ensure_table, initialize


class Pending(Record):
    run_id: Name
    sequence: PositiveInt
    plan_id: Digest
    branch: Name
    operation: Name
    capability_revision: Digest
    target: Name
    arguments_digest: Digest
    policy_revision: Digest
    reason: Text
    effect: Text
    expires_at: AwareDatetime
    remaining_calls: NonNegativeInt
    remaining_tokens: NonNegativeInt
    completed: tuple[Name, ...]
    result_refs: tuple[Digest, ...]
    binding_refs: tuple[Digest, ...]
    evidence_refs: tuple[Digest, ...]

    @property
    def request_id(self) -> str:
        return self.digest("approval-request")


class Checkpoints:
    def __init__(self, path: Path):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS pending (
                workspace TEXT NOT NULL, run_id TEXT NOT NULL, sequence INTEGER NOT NULL,
                request_id TEXT NOT NULL UNIQUE, snapshot TEXT NOT NULL,
                PRIMARY KEY(workspace,run_id,sequence)
            )""")

            db.execute("""CREATE TABLE IF NOT EXISTS decisions (
                request_id TEXT PRIMARY KEY NOT NULL, actor TEXT NOT NULL,
                outcome TEXT NOT NULL CHECK(outcome IN ('approved','rejected','cancelled','expired')),
                decided_at TEXT NOT NULL
            )""")

            # Pre-ledger pending histories cannot prove a remaining allowance.
            ensure_table(db)
            db.execute("""INSERT OR IGNORE INTO run_budget
                       SELECT DISTINCT workspace,run_id,0,0 FROM pending""")

    def suspend(self, state: Pending) -> str:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            initialize(
                db, state.workspace, state.run_id, state.remaining_calls, state.remaining_tokens
            )
            db.execute(
                """INSERT INTO pending VALUES (?,?,?,?,?)
                ON CONFLICT(request_id) DO NOTHING""",
                (
                    state.workspace,
                    state.run_id,
                    state.sequence,
                    state.request_id,
                    state.canonical(),
                ),
            )
        return state.request_id

    def restore(self, workspace: str, request_id: str) -> Pending:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                "SELECT snapshot FROM pending WHERE workspace=? AND request_id=?",
                (workspace, request_id),
            ).fetchone()
        if row is None:
            raise LookupError("checkpoint unavailable")
        return self._verify(workspace, request_id, row[0])

    @staticmethod
    def _verify(workspace: str, request_id: str, payload: str) -> Pending:
        snapshot = Pending.model_validate_json(payload)
        if snapshot.workspace != workspace or snapshot.request_id != request_id:
            raise ValueError("checkpoint integrity failure")
        return snapshot

    def waiting(self, workspace: str) -> list[Pending]:
        """Reconstruct undecided reviews without loading or calling any adapter."""
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute(
                """SELECT request_id,snapshot FROM pending
                WHERE workspace=? AND request_id NOT IN (SELECT request_id FROM decisions)
                ORDER BY run_id, sequence""",
                (workspace,),
            ).fetchall()
        return [self._verify(workspace, request_id, snapshot) for request_id, snapshot in rows]

    def decide(
        self,
        workspace: str,
        request_id: str,
        *,
        actor: str,
        reviewers: frozenset[str],
        outcome: str,
    ) -> str:
        """Record a host-authorized decision once. No execution grant is issued here."""
        if actor not in reviewers or not actor.strip():
            raise PermissionError("unauthorized reviewer")
        if outcome not in {"approved", "rejected", "cancelled"}:
            raise ValueError("invalid decision")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            state = self.restore(workspace, request_id)
            now = datetime.now(UTC)
            if state.expires_at <= now:
                outcome = "expired"
            result = db.execute(
                """INSERT INTO decisions VALUES (?,?,?,?)
                 ON CONFLICT(request_id) DO NOTHING""",
                (request_id, actor, outcome, now.isoformat()),
            )
            if result.rowcount != 1:
                raise ValueError("already decided")
        return outcome
