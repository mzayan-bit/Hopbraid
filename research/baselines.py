"""Sandbox-only diagnostic agents. No registry, credentials or real tool dispatch."""

from dataclasses import asdict
from pathlib import Path

from hopbraid.demo.gateway import MODEL, OPTIONS, Budget, choose
from hopbraid.demo.world import fixture
from hopbraid.runtime.journal import Journal

ARMS = ("simple", "schema", "docs")
SCHEMAS = {
    "read": "number: integer >= 1 -> issue record or null",
    "resolve": "reference: integer -> integer",
    "commit": "revision: string -> integer",
    "search": "() -> tools",
    "ask": "() -> suspend",
    "logs": "() -> string",
    "repository": "() -> string",
}
GUIDE = (
    "Read accepts a project-local issue number. Global IDs may point to unrelated records. "
    "Use a matching project reference directly. Otherwise search if no mapper is visible. "
    "Use the integer returned by a mapping as the read number. Ask if no mapping exists."
)


def run(db: Path, case: str, arm: str, decide=choose):
    if arm not in ARMS:
        raise ValueError("unknown arm")
    service = fixture(case)
    brief = service.brief
    tools = dict(brief["tools"])
    log = Journal(
        db,
        {
            "source": brief,
            "synthetic": True,
            "arm": arm,
            "model": MODEL,
            "options": OPTIONS,
            "mode": "local-inference",
            "provider": "ollama",
        },
    )
    budget = Budget()
    history = []

    def finish(kind, step, **payload):
        usage = asdict(budget)
        del usage["start"]
        log.append(kind, step, {**payload, "usage": usage | {"usd": 0}})
        return log.run

    try:
        for _ in range(8):
            context = {"source": brief, "available": tools, "history": history}
            if arm != "simple":
                context["schemas"] = {k: SCHEMAS[k] for k in tools}
            if arm == "docs":
                context["guide"] = GUIDE
            choice = decide(context, budget)
            action = choice.action
            proposal = log.append("observed", "proposal", {"choice": choice.model_dump()})
            if action not in tools:
                observation = {"action": action, "denied": "tool not discovered"}
            elif action == "ask":
                return finish("waiting", "clarify", missing="project number")
            elif action == "read" and arm != "simple" and choice.number < 1:
                observation = {"action": action, "denied": "number must be positive"}
            else:
                budget.tool(action)
                if action == "read":
                    result = service.read(choice.number)
                    args = {"number": choice.number}
                elif action == "resolve":
                    args = {"reference": brief["reference"]}
                    result = service.directory[args["reference"]]
                elif action == "commit":
                    args = {"revision": brief["revision"]}
                    result = service.revisions[args["revision"]]
                elif action == "search":
                    args = {}
                    result = service.catalog()
                    tools.update(result)
                else:
                    args = {}
                    result = brief["revision" if action == "logs" else "repository"]
                observation = {"action": action, "arguments": args, "result": result}
            seq = log.append("observed", action, observation | {"proposal": proposal})
            history.append(observation)
            if action == "read" and "result" in observation:
                return finish("finished", "report", report=observation["result"], citation=seq)
        return finish("failed", "limit", error="decision limit")
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        return finish("failed", "stop", error=type(exc).__name__)
