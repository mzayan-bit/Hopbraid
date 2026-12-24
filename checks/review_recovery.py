"""Run against a dedicated, empty Studio installation with no user journals."""

import argparse
import http.client
import json
from pathlib import Path

from checks.studio_recovery import post
from hopbraid.demo.world import GOALS


def action(run, kind, key=None):
    conn = http.client.HTTPConnection("127.0.0.1", 19485, timeout=8)
    try:
        conn.request(
            "POST",
            "/api/followup",
            json.dumps({"run": run, "action": kind, "key": key}),
            {"X-Hopbraid": "studio", "Content-Type": "application/json"},
        )
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"review endpoint returned {response.status}")
        return json.loads(response.read())
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["approve", "verify"])
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    if args.phase == "approve":
        if post(recent=True):
            raise RuntimeError("use an empty rehearsal journal")
        with args.receipt.open("x") as out:
            rows = post(goal=GOALS[0], variant="C")
            run = rows[0]["event"]["run_id"]
            proposal = action(run, "prepare")
            if (
                proposal["state"] != "waiting"
                or proposal["arguments"]["number"] != 5
                or proposal["operation"] != "record_local_followup"
            ):
                raise RuntimeError("unexpected synthetic proposal")
            approved = action(run, "approved", proposal["request"])
            if approved["state"] != "approved" or approved["history"]:
                raise RuntimeError("expected approval without dispatch")
            json.dump({"run": run, "approval": approved, "rows": rows}, out)
        print("Verified local approval without execution")
        return
    saved = json.loads(args.receipt.read_text())
    run = saved["run"]
    approved = saved["approval"]
    if action(run, "prepare") != approved or post(run=run) != saved["rows"]:
        raise RuntimeError("approval changed or already consumed")
    result = action(run, "dispatch", approved["request"])
    if (
        result["state"] != "confirmed"
        or result["remaining"] != approved["remaining"] - 1
        or post(run=run) != saved["rows"]
        or action(run, "prepare") != result
    ):
        raise RuntimeError("unexpected recovery result")
    print("Verified receipt and unchanged source after restart", result["remaining"], "calls left")


if __name__ == "__main__":
    main()
