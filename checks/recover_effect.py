"""Fail-stop after provider commit but before returning to the local ledger."""

import json
import os
import subprocess
import sys
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

from hopbraid.runtime.checkpoints import Pending
from hopbraid.runtime.effects import Effects, Receipt
from hopbraid.runtime.journal import digest, encode
from hopbraid.runtime.revalidate import Current

BODY = {"title": "Synthetic rollout follow-up"}
WORKSPACE = "lab"
REVIEWERS = frozenset(["reviewer"])
WRITERS = frozenset(["worker"])
CRASH = 73


def provider(root, action, **fields):
    process = subprocess.run(
        [
            sys.executable,
            "-I",
            str(Path(__file__).with_name("effect_receiver.py")),
            str(root / "provider.db"),
        ],
        input=json.dumps({"action": action, **fields}),
        text=True,
        capture_output=True,
        check=True,
        timeout=10,
    )
    return json.loads(process.stdout)


def worker(root, key, mode):
    store = Effects(root / "runtime.db")
    snapshot = store.restore(WORKSPACE, key)
    if mode == "crash":
        current = Current(snapshot, "worker", WRITERS, REVIEWERS, True, True)

        def interrupted(token, body):
            response = provider(root, "create", token=token, body=body)
            Receipt.model_validate(response)
            os._exit(CRASH)

        store.dispatch(WORKSPACE, key, current, BODY, interrupted)
        raise RuntimeError("crash point missed")
    if mode != "recover":
        raise ValueError("unexpected mode")

    def lookup(token):
        data = provider(root, "lookup", token=token)
        return Receipt.model_validate(data) if data else None

    status = store.reconcile(WORKSPACE, key, actor="worker", operators=WRITERS, lookup=lookup)
    if status != "confirmed":
        raise RuntimeError("receipt unavailable")


def exercise(root):
    db = root / "runtime.db"
    store = Effects(db)
    pending = Pending(
        workspace=WORKSPACE,
        schema_version="1",
        run_id="run",
        sequence=1,
        branch="follow-up",
        operation="create_issue",
        capability_revision=digest("v1"),
        target="lab-project",
        arguments_digest=digest(encode(BODY)),
        plan_id=digest("plan"),
        policy_revision=digest("policy"),
        reason="controlled test",
        effect="create one synthetic issue",
        expires_at=datetime.now(UTC) + timedelta(minutes=2),
        remaining_calls=1,
        remaining_tokens=0,
        completed=("search",),
        result_refs=(digest("result"),),
        binding_refs=(digest("input"),),
        evidence_refs=(digest("record"),),
    )
    key = store.suspend(pending)
    store.decide(WORKSPACE, key, actor="reviewer", reviewers=REVIEWERS, outcome="approved")

    def launch(mode, expected):
        result = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).resolve()), str(root), key, mode],
            timeout=20,
            check=False,
        )
        if result.returncode != expected:
            raise RuntimeError(f"{mode} failed: {result.returncode}")

    launch("crash", CRASH)
    counts = {"sends": 1, "effects": 1}
    if provider(root, "counts") != counts or Effects(db).outstanding(WORKSPACE) != [key]:
        raise RuntimeError("crash did not separate provider and runtime commits")
    for _ in range(2):
        launch("recover", 0)
        if provider(root, "counts") != counts:
            raise RuntimeError("duplicate delivery")
    history = Effects(db).history(WORKSPACE, key)
    states = [row["state"] for row in history]
    if states != ["dispatching", "reconciling", "confirmed"]:
        raise RuntimeError("unexpected transitions")
    return {
        **counts,
        "states": states,
        "receipt": Receipt.model_validate_json(history[-1]["receipt"]).provider_id,
    }


if __name__ == "__main__":
    if len(sys.argv) > 1:
        worker(Path(sys.argv[1]), *sys.argv[2:])
    else:
        with tempfile.TemporaryDirectory() as directory:
            print(json.dumps(exercise(Path(directory))))
