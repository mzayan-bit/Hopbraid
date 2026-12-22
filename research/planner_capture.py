"""Collect paired initial suggestions once, before policy or strategy is assigned."""

import json
from pathlib import Path
from time import monotonic

from checks.ollama_local import request, server
from hopbraid.demo.gateway import MODEL, OPTIONS, Budget, choose
from hopbraid.demo.world import fixture

CASES = ("1A", "2B", "3C", "4D", "5A", "6B", "7C", "8D")
MODEL_HASH = "500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41"


def capture(folder):
    folder.mkdir(exist_ok=False, parents=True)
    with server():
        if {m["name"]: m["digest"] for m in request("tags")["models"]}[MODEL] != MODEL_HASH:
            raise ValueError("model drift")
        metadata = {
            "ollama": request("version"),
            "model": MODEL,
            "digest": MODEL_HASH,
            "options": OPTIONS,
        }
        (folder / "config.json").write_text(json.dumps(metadata, indent=2) + "\n")
        with (folder / "suggestions.jsonl").open("x") as f:
            for repeat in (1, 2):
                for case in CASES if repeat == 1 else reversed(CASES):
                    brief = fixture(case).brief
                    budget = Budget()
                    try:
                        choice = choose(
                            {"source": brief, "available": brief["tools"], "history": []}, budget
                        )
                        proposal = choice.model_dump()
                    except (OSError, ValueError, RuntimeError, KeyError) as e:
                        proposal = {"error": type(e).__name__}
                    row = {
                        "case": case,
                        "repeat": repeat,
                        "proposal": proposal,
                        "inputs": budget.inputs,
                        "outputs": budget.outputs,
                        "seconds": round(monotonic() - budget.start, 4),
                    }
                    print(json.dumps(row), file=f, flush=True)
                    print(case, repeat, flush=True)


if __name__ == "__main__":
    capture(Path("artifacts/planning"))
