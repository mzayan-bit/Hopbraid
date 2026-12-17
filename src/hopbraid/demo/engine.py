"""Run a bounded synthetic inquiry. Model proposals never grant read authority."""

from dataclasses import asdict
from pathlib import Path

from hopbraid.runtime.journal import Journal

from .gateway import MODEL, OPTIONS, Budget, Choice, choose
from .world import fixture


def control(context, budget):
    brief = context["source"]
    if brief["namespace"] == "project":
        return Choice(action="read", number=brief["reference"])
    for event in context["history"]:
        if event["action"] in ("resolve", "commit"):
            return Choice(action="read", number=event["result"])
    return Choice(
        action="resolve"
        if "resolve" in context["available"]
        else "ask"
        if context["history"]
        else "search",
        number=0,
    )


def investigate(path: Path, case: str, *, scripted=False):
    service = fixture(case)
    brief = service.brief
    tools = dict(brief["tools"])
    history = []
    budget = Budget()
    log = Journal(
        path,
        {
            "synthetic": True,
            "source": brief,
            "mode": "local-inference",
            "provider": "control" if scripted else "ollama",
            "model": None if scripted else MODEL,
            "options": None if scripted else OPTIONS,
        },
    )
    number = brief["reference"] if brief["namespace"] == "project" else None
    source = 1

    def usage():
        return {k: v for k, v in asdict(budget).items() if k != "start"} | {"usd": 0}

    try:
        for _ in range(8):
            context = {"source": brief, "available": tools, "history": history}
            choice = (control if scripted else choose)(context, budget)
            action = choice.action
            log.append("observed", "proposal", {"choice": choice.model_dump(), "usage": usage()})
            if action not in tools or (
                action == "read" and (number is None or number != choice.number)
            ):
                observation = {
                    "action": action,
                    "denied": "Unavailable tool or unproven project number",
                }
            elif action == "ask":
                log.append(
                    "waiting",
                    "clarify",
                    {
                        "missing": "project number",
                        "question": f"Which issue number in project {brief['project']} corresponds to reference {brief['reference']}?",
                        "usage": usage(),
                    },
                )
                return log.run
            else:
                budget.tool(action)
                if action == "search":
                    result = service.catalog()
                    tools.update(result)
                elif action == "resolve":
                    result = service.directory[brief["reference"]]
                elif action == "commit":
                    result = service.revisions[brief["revision"]]
                elif action == "logs":
                    result = brief["revision"]
                elif action == "repository":
                    result = brief["repository"]
                else:
                    result = service.read(choice.number)
                observation = {"action": action, "result": result, "from": source}
            seq = log.append("observed", action, observation)
            history.append(observation)
            if "denied" in observation:
                continue
            if action in ("resolve", "commit"):
                number = observation["result"]
                source = seq
            if action == "read":
                log.append(
                    "finished",
                    "report",
                    {
                        "report": observation["result"],
                        "citation": seq,
                        "binding": source,
                        "usage": usage(),
                    },
                )
                return log.run
        raise RuntimeError("decision limit")
    except (OSError, ValueError, RuntimeError, KeyError) as e:
        log.append("failed", "stop", {"error": type(e).__name__, "usage": usage()})
        return log.run
