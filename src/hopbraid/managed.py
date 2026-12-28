"""Trusted-host, read-only execution over current registry declarations."""

from collections.abc import Callable
from dataclasses import dataclass

from hopbraid.adapters.registry import ReadTool, Registry
from hopbraid.contracts.capability import FieldClaim
from hopbraid.retrieval.facts import Fact, fact
from hopbraid.runtime.journal import digest, encode
from hopbraid.sdk import Identity, PlanRequest, compile_plan


def annotate(tool: ReadTool, claims: dict[tuple[str, str], tuple[str, str, str]]) -> ReadTool:
    """Apply host-reviewed semantic declarations to the existing wire fields."""
    from dataclasses import replace

    sig = tool.signature
    cap = sig.capability
    fields = {}
    used = set()
    for side in ("inputs", "outputs"):
        annotated = []
        if getattr(cap, side) is None:
            continue
        for field in getattr(cap, side):
            key = (side, field.path)
            if key in claims:
                entity, namespace, scope = claims[key]
                field = FieldClaim.model_validate(
                    field.model_dump()
                    | {
                        "entity": entity,
                        "namespace": namespace,
                        "scope": scope,
                        "basis": "declared",
                    }
                )
                used.add(key)
            annotated.append(field)
        fields[side] = tuple(annotated)
    if used != set(claims):
        raise ValueError("unknown declared field")
    return replace(tool, signature=replace(sig, capability=cap.model_copy(update=fields)))


@dataclass(frozen=True)
class ReadResult:
    plan_id: str
    value: object
    evidence: tuple[dict, ...]


async def investigate(
    registry: Registry,
    identity: Callable[[], Identity],
    goal: str,
    target: FieldClaim,
    *,
    limit=6,
    budget=None,
):
    """Compile from authorized reads only. This path accepts no externally supplied plans."""
    start = identity()
    if registry.workspace != start.workspace or type(limit) is not int or not 1 <= limit <= 12:
        raise PermissionError("invalid read context")
    caps = registry.discover(start.grants)
    request = PlanRequest(
        schema_version="1",
        workspace=start.workspace,
        goal=goal,
        known=(),
        target=target,
        tools=caps,
    )
    compiled = compile_plan(request, start)
    if len(compiled.plan.steps) > limit or any(s.missing for s in compiled.plan.steps):
        raise ValueError("unresolved or over budget")
    by_id = {t.capability_id: t for t in caps}
    values: dict[Fact, list[tuple[str, object]]] = {}
    trace = []

    def resolve(key):
        options = values.get(key, [])
        if not options or len({encode({"value": v}) for _, v in options}) != 1:
            raise ValueError("missing or conflicting values")
        return options[0][1]

    required = set()

    def revalidate():
        current = identity()
        if (current.workspace, current.actor) != (start.workspace, start.actor):
            raise PermissionError("identity changed")
        if not current.grants.issuperset(required):
            raise PermissionError("read authority changed")
        return current

    for step in compiled.plan.steps:
        cap = by_id[compiled.operations[step.key]]
        required.update(cap.permissions)
        current = revalidate()
        args = {f.path: resolve(fact(f)) for f in cap.inputs}
        sources = {f.path: [s for s, _ in values[fact(f)]] for f in cap.inputs}
        response = await registry.call(
            cap.capability_id, step.capability_revision, args, grants=current.grants, budget=budget
        )
        for field in cap.outputs or ():
            key = fact(field)
            if key and field.path in response:
                values.setdefault(key, []).append(
                    (step.key + "." + field.path, response[field.path])
                )
        trace.append(
            {
                "step": step.key,
                "capability": cap.capability_id,
                "sources": sources,
                "revision": cap.revision,
                "output_digest": digest(encode(response)),
            }
        )
    # Authority may have changed while the last adapter was awaiting a response.
    revalidate()
    return ReadResult(compiled.plan.plan_id, resolve(fact(target)), tuple(trace))
