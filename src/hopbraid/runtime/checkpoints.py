"""Write-once pending snapshots. Store protected references, not raw tool payloads."""

import sqlite3
from contextlib import closing
from pathlib import Path

from pydantic import AwareDatetime, NonNegativeInt, PositiveInt

from hopbraid.contracts.base import Digest, Name, Record, Text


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

    def suspend(self, state: Pending) -> str:
        with closing(sqlite3.connect(self.path)) as db, db:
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
        snapshot = Pending.model_validate_json(row[0])
        if snapshot.workspace != workspace or snapshot.request_id != request_id:
            raise ValueError("checkpoint integrity failure")
        return snapshot
