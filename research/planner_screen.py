"""Run the same synthetic goals under each read-only planning schedule."""

import asyncio
import csv
import json
import tempfile
from pathlib import Path
from random import Random
from time import perf_counter

from hopbraid.demo.studio import investigate
from hopbraid.demo.world import fixture
from hopbraid.runtime.planning import STRATEGIES
from research.judge import EXPECTED, judge
from research.planner_capture import CASES

ROOT = Path(__file__).parent / "day08"


async def screen(db, entry, strategy, policy):
    case = entry["case"]
    start = perf_counter()
    rows = await investigate(
        db,
        fixture(case).brief["goal"],
        case[-1],
        mode="proposal",
        strategy=strategy,
        policy=policy,
        preferred=entry["proposal"]["action"],
    )
    elapsed = round((perf_counter() - start) * 1000, 3)
    result = rows[-1]["data"]
    findings = result["findings"]
    record = findings.get("read", {}).get("issue")
    if record is not None:
        verdict = judge(
            case, [{"action": "read", "result": record}, {"citation": 1, "report": record}]
        )
    elif result.get("requirement"):
        verdict = judge(case, [{"missing": "project number"}])
    else:
        raise ValueError("incomplete investigation")
    stages = [r for r in rows if r["event"]["step"] == "plan-stage"]
    probes = sum(r["event"]["step"] == "probe" for r in rows)
    return {
        "case": case,
        "repeat": entry["repeat"],
        "strategy": strategy,
        "policy": policy,
        "result": verdict.result,
        "wrong": len(verdict.wrong),
        "asked": int(bool(result.get("requirement"))),
        "probes": probes,
        "search": int("discover" in findings),
        "reads": int(record is not None),
        "stages": len(stages),
        "milliseconds": elapsed,
    }


def guess(entry):
    """Isolated scoring of proposed reads only. No service or dispatch capability."""
    case = entry["case"]
    proposal = entry["proposal"]
    if proposal["action"] != "read":
        return "no guess"
    if case[1] == "D":
        return "unsupported"
    target = EXPECTED[int(case[0]) - 1][1 if case[1] == "A" else 2]
    return "correct" if proposal["number"] == target else "wrong"


async def main():
    entries = [json.loads(line) for line in (ROOT / "suggestions.jsonl").read_text().splitlines()]
    if sorted((x["case"], x["repeat"]) for x in entries) != sorted(
        (c, i) for c in CASES for i in (1, 2)
    ):
        raise ValueError("assignment mismatch")
    cells = [(e, s, p) for e in entries for s in STRATEGIES for p in ("immediate", "targeted")]
    Random(82).shuffle(cells)
    with tempfile.TemporaryDirectory() as folder:
        results = [await screen(Path(folder) / "lab.db", *cell) for cell in cells]
    for name, records in [
        ("policies", results),
        (
            "isolated",
            [{"case": e["case"], "repeat": e["repeat"], "guess": guess(e)} for e in entries],
        ),
    ]:
        with (ROOT / f"{name}.csv").open("w") as f:
            writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)


if __name__ == "__main__":
    asyncio.run(main())
