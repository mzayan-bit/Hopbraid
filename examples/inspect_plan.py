"""Compile and inspect a local plan and its unresolved variant without tool execution."""

import json
from pathlib import Path

from hopbraid.sdk import LOCAL, PlanRequest, compile_plan


def main():
    source = Path(__file__).with_name("lookup.json")
    request = PlanRequest.model_validate_json(source.read_bytes())
    result = compile_plan(request, LOCAL)
    if len(result.operations) != 2 or result.plan.steps[-1].requires != ("step-1",):
        raise RuntimeError("unexpected dependency chain")
    for step in result.plan.steps:
        print(step.key, result.operations[step.key], "requires", step.requires)

    # Revalidate the edited document so every capability stays in scope.
    edited = request.model_dump(mode="json")
    edited["tools"] = [t for t in edited["tools"] if t["operation"] == "read_issue"]
    reduced = PlanRequest.model_validate_json(json.dumps(edited))
    blocked = compile_plan(reduced, LOCAL)
    if blocked.operations or not blocked.plan.steps[0].missing:
        raise RuntimeError("expected an unresolved target")
    print(blocked.plan.reason, blocked.plan.steps[0].missing)


if __name__ == "__main__":
    main()
