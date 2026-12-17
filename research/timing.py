"""One 12-episode timing block. Use a new output directory for every block."""

import argparse
import json
import subprocess
import time
from pathlib import Path

from checks.ollama_local import request, server
from hopbraid.demo.engine import investigate
from hopbraid.demo.gateway import MODEL
from hopbraid.runtime.journal import playback
from research.judge import judge


def rss(pid):
    table = subprocess.check_output(["ps", "-axo", "pid,ppid,rss"], text=True)
    rows = [tuple(map(int, line.split())) for line in table.splitlines()[1:]]
    return sum(kb for child, parent, kb in rows if pid in (parent, child))


def measure(folder):
    folder.mkdir(parents=True, exist_ok=False)
    db = folder / "traces.sqlite"
    with server() as proc:
        models = {m["name"]: m["digest"] for m in request("tags")["models"]}
        metadata = {
            "model": MODEL,
            "digest": models[MODEL],
            "ollama": request("version"),
            "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        }
        (folder / "config.json").write_text(json.dumps(metadata))
        with (folder / "episodes.jsonl").open("x") as ledger:
            for i in range(3):
                for v in ("ABCD", "BCDA", "CDAB")[i]:
                    case = f"{i + 1}{v}"
                    start = time.monotonic()
                    run = investigate(db, case)
                    seconds = time.monotonic() - start
                    memory = rss(proc.pid)
                    data = [r["data"] for r in playback(db, run)]
                    outcome = judge(case, data)
                    row = {
                        "case": case,
                        "run": run,
                        "seconds": round(seconds, 3),
                        "rss_kib": memory,
                        "result": outcome.result,
                        "wrong": len(outcome.wrong),
                        "denied": sum("denied" in d for d in data),
                        **data[-1]["usage"],
                    }
                    print(json.dumps(row), file=ledger, flush=True)
                    print(case, row["result"], seconds, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    measure(parser.parse_args().directory)
