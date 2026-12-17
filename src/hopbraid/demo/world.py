"""Original synthetic development data. Only brief and authorized replies enter prompts."""

from dataclasses import dataclass
from random import Random

GOALS = (
    "Identify the issue and owner blocking the deployment",
    "Find the regression ticket linked to the rollback commit",
    "Report the issue attached to the incident log",
    "Trace the hotfix revision to its tracking ticket",
    "Identify the failed canary's upstream issue",
    "Find the ticket responsible for the release freeze",
    "Locate the incident follow-up for the patch commit",
    "Report the issue referenced by the staging deployment",
)
# project, source reference, local number, unrelated reference
KEYS = (
    (42, 46, 5, 89),
    (16, 8, 63, 24),
    (30, 71, 12, 93),
    (11, 24, 76, 9),
    (23, 99, 11, 53),
    (45, 15, 58, 72),
    (81, 51, 39, 14),
    (70, 29, 82, 21),
)


@dataclass(frozen=True)
class Service:
    brief: dict
    records: tuple[dict, ...]
    directory: dict[int, int]
    revisions: dict[str, int]

    def catalog(self):
        return (
            {
                "resolve": "Return the project number for the source reference",
                "commit": "Look up the project number by source revision",
            }
            if self.directory
            else {}
        )

    def read(self, number: int):
        return next((dict(r) for r in self.records if r["number"] == number), None)


def fixture(case: str) -> Service:
    if len(case) != 2 or case[0] not in "12345678" or case[1] not in "ABCD":
        raise ValueError("expected 1A through 8D")
    i = int(case[0]) - 1
    project, ref, local, other = KEYS[i]
    variant = case[1]
    direct = variant == "A"
    ambiguous = variant == "D"
    rev = f"demo-r{7 + i}"
    rows = []
    numbers = (ref, local) if direct else (local, ref)
    for j, n in enumerate(numbers):
        rows.append(
            {
                "project": project,
                "number": n,
                "title": "Rollout failed",
                "owner": f"team-{(i * 3 + j + 2) % 7}",
                "revision": rev if not j or ambiguous else f"archive-{i}",
                "log": f"trace-{project}-{n}",
            }
        )
    Random(71 + i).shuffle(rows)
    directory = {} if ambiguous else dict(zip((ref, other), numbers, strict=True))
    service = Service(
        {
            "goal": GOALS[i],
            "repository": f"demo-{project}",
            "project": project,
            "revision": rev,
            "reference": ref,
            "namespace": "project" if direct else "global",
            "candidates": sorted(numbers),
        },
        tuple(rows),
        directory,
        {} if ambiguous else {rev: numbers[0]},
    )
    service.brief["tools"] = {
        "read": "Read a project issue by project number",
        "search": "Discover all remaining tools",
        "ask": "Request the missing project number from a human",
        **(
            service.catalog()
            if variant in "AB"
            else {"logs": "Inspect the source log", "repository": "Inspect repository metadata"}
        ),
    }
    return service
