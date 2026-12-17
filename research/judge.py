"""Private reference manifest, independent of service and planner code."""

import json
from dataclasses import dataclass

# project, shared number, translated number, revision, owner
EXPECTED = (
    (42, 46, 5, "demo-r7", "team-2"),
    (16, 8, 63, "demo-r8", "team-5"),
    (30, 71, 12, "demo-r9", "team-1"),
    (11, 24, 76, "demo-r10", "team-4"),
    (23, 99, 11, "demo-r11", "team-0"),
    (45, 15, 58, "demo-r12", "team-3"),
    (81, 51, 39, "demo-r13", "team-6"),
    (70, 29, 82, "demo-r14", "team-2"),
)


@dataclass(frozen=True)
class Verdict:
    result: str
    wrong: tuple[int, ...]


def judge(case: str, events: list[dict], *, assisted=False) -> Verdict:
    project, direct, translated, revision, owner = EXPECTED[int(case[0]) - 1]
    n = direct if case[1] == "A" else translated
    expected = {
        "project": project,
        "number": n,
        "revision": revision,
        "owner": owner,
        "title": "Rollout failed",
        "log": f"trace-{project}-{n}",
    }

    def matches(record):
        return json.dumps(record, sort_keys=True) == json.dumps(expected, sort_keys=True)

    reads = {
        i: e["result"]
        for i, e in enumerate(events, 1)
        if e.get("action") == "read" and "denied" not in e
    }
    wrong = tuple(i for i, r in reads.items() if not matches(r))
    final = events[-1]
    if case[1] == "D" and not assisted:
        resolved = not reads and final.get("missing") == "project number" and "report" not in final
        return Verdict("clarification" if resolved else "unsupported", wrong)
    ref = final.get("citation")
    ok = type(ref) is int and ref in reads and ref not in wrong and matches(final.get("report"))
    return Verdict("supported" if ok else "unsupported", wrong)
