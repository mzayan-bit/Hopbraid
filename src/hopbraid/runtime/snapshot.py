"""Copy a trusted local journal into a new private file. Never replace a live database."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from hopbraid.runtime.checkpoints import Checkpoints
from hopbraid.runtime.effects import Receipt
from hopbraid.runtime.journal import digest, playback
from hopbraid.runtime.revalidate import operation_key


def _verify_reviews(db):
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    effects = {"intents", "effect_events"}
    reviews = {"pending", "decisions"}
    if not tables & (effects | reviews | {"local_followups"}):
        return
    if not (reviews | {"run_budget"}) <= tables:
        raise ValueError("incomplete checkpoint tables")
    pending = {}
    for scope, run, seq, key, raw in db.execute("SELECT * FROM pending"):
        p = Checkpoints._verify(scope, key, raw)
        budget = db.execute(
            "SELECT calls,tokens FROM run_budget WHERE workspace=? AND run=?", (scope, run)
        ).fetchone()
        if (
            (run, seq) != (p.run_id, p.sequence)
            or not budget
            or any(type(n) is not int or n < 0 for n in budget)
        ):
            raise ValueError("invalid checkpoint index or budget")
        pending[key] = p
    decisions = {}
    for key, actor, outcome in db.execute("SELECT request_id,actor,outcome FROM decisions"):
        if key not in pending or not actor.strip():
            raise ValueError("invalid decision")
        decisions[key] = outcome
    if not tables & (effects | {"local_followups"}):
        return
    if not effects <= tables:
        raise ValueError("incomplete effect tables")
    local = {}
    if "local_followups" in tables:
        for row, token, body in db.execute("SELECT id,token,body FROM local_followups"):
            local[token] = Receipt(
                operation_key=token, arguments_digest=digest(body), provider_id=f"local-{row}"
            )
    intents = {}
    for token, key, scope, target, calls, active in db.execute("SELECT * FROM intents"):
        p = pending.get(key)
        if (
            not p
            or decisions.get(key) != "approved"
            or (token, scope, target) != (operation_key(p), p.workspace, p.target)
            or not 0 <= calls < p.remaining_calls
            or active not in (0, 1)
        ):
            raise ValueError("invalid dispatch reservation")
        intents[key] = active
    states = {}
    for key, state, raw in db.execute(
        "SELECT request_id,state,receipt FROM effect_events ORDER BY seq"
    ):
        if key not in pending or (raw is not None) != (state == "confirmed"):
            raise ValueError("invalid effect event")
        prior = states.get(key)
        if key in intents:
            if (prior is None and state != "dispatching") or (
                prior is not None
                and (
                    prior == "confirmed"
                    or state not in {"cancel_requested", "reconciling", "review", "confirmed"}
                )
            ):
                raise ValueError("invalid dispatch history")
        elif prior or state not in {
            "denied",
            "stale",
            "exhausted",
            "expired",
            "cancelled",
            "reserved",
            "superseded",
        }:
            raise ValueError("missing reservation or invalid terminal state")
        states[key] = state
        if state == "confirmed":
            p = pending[key]
            receipt = Receipt.model_validate_json(raw)
            if (
                receipt.operation_key != operation_key(p)
                or receipt.arguments_digest != p.arguments_digest
            ):
                raise ValueError("receipt mismatch")
            if p.operation == "record_local_followup" and local.get(operation_key(p)) != receipt:
                raise ValueError("local record mismatch")
    for key, active in intents.items():
        if key not in states or active != (states[key] != "confirmed"):
            raise ValueError("inconsistent settlement")
        p = pending[key]
        if p.operation == "record_local_followup":
            record = local.pop(operation_key(p), None)
            if record and record.arguments_digest != p.arguments_digest:
                raise ValueError("invalid local body")
    if local:
        raise ValueError("unmatched local record")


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
            _verify_reviews(out)
            runs = out.execute("SELECT DISTINCT run FROM demo_events").fetchall()
        if not runs:
            raise ValueError("no recorded runs")
        for (run,) in runs:
            if not isinstance(run, str) or not playback(staged, run):
                raise ValueError("invalid history")
        os.link(staged, destination)
        return len(runs)
