"""Two-phase synthetic recovery check for a dedicated, trusted loopback installation."""

import argparse
import http.client
import json
from pathlib import Path

from hopbraid.demo.world import GOALS


def post(**payload):
    conn = http.client.HTTPConnection("127.0.0.1", 19485, timeout=10)
    try:
        conn.request(
            "POST",
            "/api/studio",
            json.dumps(payload),
            {"X-Hopbraid": "studio", "Content-Type": "application/json"},
        )
        res = conn.getresponse()
        if res.status != 200:
            raise RuntimeError(f"Studio returned {res.status}")
        return json.loads(res.read())
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["begin", "verify"])
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    if args.phase == "begin":
        with args.receipt.open("x") as output:
            rows = post(goal=GOALS[0], variant="D")
            if rows[-1]["event"]["kind"] != "waiting":
                raise RuntimeError("expected a wait")
            json.dump(rows, output)
        print("Saved waiting prefix", len(rows))
        return
    before = json.loads(args.receipt.read_text())
    run = before[0]["event"]["run_id"]
    if post(run=run) != before:
        raise RuntimeError("history changed")
    after = post(run=run, answer=5)
    if (
        after[: len(before)] != before
        or after[-1]["event"]["kind"] != "finished"
        or post(run=run) != after
    ):
        raise RuntimeError("continuation mismatch")
    print("Verified waiting prefix and replay after clarification", len(after))


if __name__ == "__main__":
    main()
