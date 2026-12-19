"""Run each assigned development cell at most once per folder."""

import json
import subprocess
from pathlib import Path
from time import monotonic

from checks.ollama_local import request, server
from research.baselines import ARMS, MODEL, run


def assignments():
    for i in range(8):
        for j in range(4):
            case = str(i + 1) + "ABCD"[(i + j) % 4]
            for a in range(3):
                yield case, ARMS[(i + j + a) % 3]


def measure(folder: Path, cells=assignments):
    folder.mkdir(parents=True, exist_ok=True)
    with server():
        digest = {m["name"]: m["digest"] for m in request("tags")["models"]}[MODEL]
        if digest != "500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41":
            raise ValueError("model drift")
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        version = request("version")["version"]
        for case, arm in cells():
            cell = folder / f"{case}-{arm}"
            if cell.with_suffix(".json").exists():
                continue
            db = cell.with_suffix(".sqlite")
            if db.exists():
                raise RuntimeError("review interrupted attempt before continuing")
            start = monotonic()
            run_id = run(db, case, arm)
            row = {
                "case": case,
                "arm": arm,
                "run": run_id,
                "model_digest": digest,
                "ollama": version,
                "commit": commit,
                "seconds": round(monotonic() - start, 3),
            }
            with cell.with_suffix(".json").open("x") as f:
                json.dump(row, f)
            print(case, arm, row["seconds"], flush=True)


if __name__ == "__main__":
    measure(Path("artifacts/opening"))
