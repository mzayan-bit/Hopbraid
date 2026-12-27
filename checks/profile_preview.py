"""Measure one local Studio server in a fresh process with synthetic requests only."""

import argparse
import json
import resource
import select
import subprocess
import sys
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from checks.studio_recovery import post
from hopbraid.demo.world import GOALS
from hopbraid.runtime.planning import STRATEGIES


def measure():
    samples = {"investigate": [], "replay": [], "recent": []}
    runs = []
    for i in range(30):
        start = perf_counter()
        rows = post(goal=GOALS[0], variant="C", strategy=STRATEGIES[i % len(STRATEGIES)])
        samples["investigate"].append(perf_counter() - start)
        last = rows[-1]
        if (
            last["event"]["kind"] != "finished"
            or last["data"]["findings"]["read"]["issue"]["number"] != 5
        ):
            raise RuntimeError("wrong control result")
        run = last["event"]["run_id"]
        runs.append(run)
        start = perf_counter()
        replay = post(run=run)
        samples["replay"].append(perf_counter() - start)
        if replay != rows:
            raise RuntimeError("replay drift")
    for _ in range(10):
        start = perf_counter()
        index = post(recent=True)
        samples["recent"].append(perf_counter() - start)
        if len(set(runs)) != 30 or [item["run"] for item in index] != runs[::-1]:
            raise RuntimeError("history index mismatch")
    return {
        name + "_median_ms": round(1000 * median(values), 2) for name, values in samples.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, help="extracted preview with installed .venv")
    root = parser.parse_args().preview
    if (
        sys.platform not in {"darwin", "linux"}
        or resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    ):
        raise RuntimeError("use a fresh Python process on macOS or Linux")
    python = sys.executable if not root else root.resolve() / ".venv/bin/python"
    server = (
        Path(__file__).with_name("studio_server.py")
        if not root
        else root.resolve() / "checks/studio_server.py"
    )
    with TemporaryDirectory() as folder:
        journal = Path(folder) / "profile.sqlite"
        start = perf_counter()
        with subprocess.Popen(
            [python, "-I", server, "--journal", journal], cwd=folder, stdout=subprocess.PIPE
        ) as proc:
            try:
                if (
                    not select.select([proc.stdout], [], [], 15)[0]
                    or proc.stdout.readline().strip() != b"http://127.0.0.1:19485"
                ):
                    raise RuntimeError("private Studio failed to bind")
                startup = perf_counter() - start
                result = measure()
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
        peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        result.update(
            startup_ms=round(startup * 1000, 2),
            server_peak_mib=round(peak / (1024**2 if sys.platform == "darwin" else 1024), 2),
            journal_bytes=journal.stat().st_size,
        )
        print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
