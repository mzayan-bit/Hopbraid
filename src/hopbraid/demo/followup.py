"""Fixed local Studio action. No client-supplied operation, authority or provider URL."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta

from hopbraid.demo.studio import Ineligible
from hopbraid.demo.world import fixture
from hopbraid.runtime.budget import Budget
from hopbraid.runtime.checkpoints import Pending
from hopbraid.runtime.effects import Effects, Receipt
from hopbraid.runtime.journal import digest, encode, playback
from hopbraid.runtime.revalidate import Current

LOCAL = frozenset({"local"})
REVISION = digest("demo/local-follow-up/v1")
POLICY = digest("demo/local-review/v1")


def receiver(path, token, body=None):
    """Idempotent synthetic provider transaction, separate from dispatch settlement."""
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS local_followups(
            id INTEGER PRIMARY KEY,token TEXT UNIQUE NOT NULL,body TEXT UNIQUE NOT NULL)""")
        if body is not None:
            db.execute(
                "INSERT OR IGNORE INTO local_followups(token,body) VALUES(?,?)", (token, body)
            )
        row = db.execute("SELECT id,body FROM local_followups WHERE token=?", (token,)).fetchone()
        if row:
            return Receipt(
                operation_key=token, arguments_digest=digest(row[1]), provider_id=f"local-{row[0]}"
            )
        return None


def review(path, run, action, key=None, *, actor="local", reviewers=LOCAL, writers=LOCAL):
    if actor != "local" or not path.is_file() or not isinstance(run, str):
        raise PermissionError("local operator required")
    rows = playback(path, run)
    config = rows[0]["data"]
    last = rows[-1]
    if (
        config.get("mode") != "pause"
        or "call_limit" not in config
        or config.get("synthetic") is not True
        or last["event"]["kind"] != "finished"
        or last["data"].get("status") != "completed"
        or any(
            row["event"]["workspace"] != "demo" or row["event"]["actor"] != "local" for row in rows
        )
    ):
        raise Ineligible("Select a completed local investigation with a tracked budget.")
    issue = next(
        row["data"]["result"]["issue"]
        for row in rows
        if row["event"]["step"] in ("read", "assisted-read") and row["data"].get("result")
    )
    args = {field: issue[field] for field in ("project", "number", "revision", "owner", "title")}
    body = encode(args)
    store = Effects(path)
    budget = Budget(path, "demo", run)
    calls, tokens = budget.balance()
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS local_followups(
            id INTEGER PRIMARY KEY,token TEXT UNIQUE NOT NULL,body TEXT UNIQUE NOT NULL)""")
        exists = db.execute("SELECT 1 FROM local_followups WHERE body=?", (body,)).fetchone()
        prior = db.execute(
            "SELECT request_id FROM pending WHERE workspace='demo' AND run_id=? AND sequence=?",
            (run, len(rows) + 1),
        ).fetchone()
    if not prior:
        if action != "prepare" or key is not None:
            raise Ineligible("Prepare a request first.")
        if exists or not calls:
            raise Ineligible("A follow-up already exists or the run budget is exhausted.")
        snapshot = Pending(
            schema_version="1",
            workspace="demo",
            run_id=run,
            sequence=len(rows) + 1,
            branch="followup",
            operation="record_local_followup",
            capability_revision=REVISION,
            target=f"project-{issue['project']}-issue-{issue['number']}",
            arguments_digest=digest(body),
            plan_id=last["event"]["plan_id"],
            policy_revision=POLICY,
            reason="The local journal will be modified.",
            effect="Create one synthetic follow-up in this installation. No external issue is sent.",
            expires_at=datetime.now(UTC) + timedelta(hours=1),
            remaining_calls=calls,
            remaining_tokens=tokens,
            completed=tuple(
                r["event"]["step"] for r in rows if r["data"].get("status") == "completed"
            ),
            result_refs=(digest(encode(issue)),),
            binding_refs=(digest(body),),
            evidence_refs=(digest(encode({"history": rows})),),
        )
        key = store.suspend(snapshot)
    elif action == "prepare":
        key = prior[0]
    elif not isinstance(key, str) or key != prior[0]:
        raise PermissionError("wrong review")
    pending = store.restore("demo", key)
    if action in ("approved", "rejected"):
        store.decide("demo", key, actor=actor, reviewers=reviewers, outcome=action)
    elif action == "cancel":
        store.cancel("demo", key, actor=actor, operators=reviewers)
    elif action == "dispatch":
        live = fixture(config["case"])
        now = pending.model_copy(
            update={
                "capability_revision": REVISION,
                "policy_revision": POLICY,
                "plan_id": last["event"]["plan_id"],
                "evidence_refs": (digest(encode({"history": rows})),),
            }
        )
        current = Current(
            now, actor, writers, reviewers, True, not exists and issue in live.records
        )
        store.dispatch("demo", key, current, args, lambda token, raw: receiver(path, token, raw))
    elif action == "reconcile":
        store.reconcile(
            "demo", key, actor=actor, operators=writers, lookup=lambda token: receiver(path, token)
        )
    elif action != "prepare":
        raise ValueError("unknown action")
    with closing(sqlite3.connect(path)) as db:
        decision = db.execute(
            "SELECT actor,outcome,decided_at FROM decisions WHERE request_id=?", (key,)
        ).fetchone()
    history = store.history("demo", key)
    status = history[-1]["state"] if history else decision[1] if decision else "waiting"
    if status in ("waiting", "approved") and datetime.now(UTC) >= pending.expires_at:
        status = "expired"
    return {
        "request": key,
        "operation": pending.operation,
        "target": pending.target,
        "arguments": args,
        "effect": pending.effect,
        "reason": pending.reason,
        "expires": pending.expires_at.isoformat(),
        "remaining": budget.balance()[0],
        "state": status,
        "decision": decision,
        "history": history,
    }
