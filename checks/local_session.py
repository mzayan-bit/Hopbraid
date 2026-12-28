"""Run a disposable investigation, approval, recovery and clarification without a UI."""

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from hopbraid.demo.followup import review
from hopbraid.demo.studio import clarify, investigate, studio_history
from hopbraid.demo.world import GOALS
from hopbraid.runtime.snapshot import snapshot


def exercise(folder: Path):
    journal, restored = folder / "live.sqlite", folder / "restore.sqlite"
    rows = asyncio.run(investigate(journal, GOALS[0], "C"))
    run = rows[0]["event"]["run_id"]
    if rows[-1]["data"]["findings"]["read"]["issue"]["number"] != 5:
        raise RuntimeError("wrong issue")
    proposal = review(journal, run, "prepare")
    key = proposal["request"]
    approved = review(journal, run, "approved", key)
    if approved["state"] != "approved" or approved["history"]:
        raise RuntimeError("unexpected dispatch")
    wait = asyncio.run(investigate(journal, GOALS[0], "D"))
    if wait[-1]["event"]["kind"] != "waiting" or snapshot(journal, restored) != 2:
        raise RuntimeError("missing checkpoint")
    if review(restored, run, "prepare") != approved:
        raise RuntimeError("approval drift")
    receipt = review(restored, run, "dispatch", key)
    if (
        receipt["state"] != "confirmed"
        or receipt["remaining"] != approved["remaining"] - 1
        or review(restored, run, "prepare") != receipt
        or studio_history(restored, run) != rows
    ):
        raise RuntimeError("receipt or replay mismatch")
    pending = wait[0]["event"]["run_id"]
    result = clarify(restored, pending, 5, actor="local", readers=frozenset({"local"}))
    if (
        result[: len(wait)] != wait
        or result[-1]["event"]["kind"] != "finished"
        or studio_history(journal, pending) != wait
    ):
        raise RuntimeError("clarification changed source evidence")
    print(
        "Synthetic session verified issue 5, restored approval, receipt, replay and clarification"
    )


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        exercise(Path(folder))
