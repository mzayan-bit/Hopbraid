"""Planning-only SDK. The caller supplies approved metadata and no execution handles."""

from dataclasses import dataclass
from typing import Self

from pydantic import Field, model_validator

from hopbraid.contracts.base import Name, Record, Text
from hopbraid.contracts.capability import Capability, FieldClaim
from hopbraid.contracts.workflow import Plan, Step
from hopbraid.retrieval.bm25 import BM25
from hopbraid.retrieval.catalog import Snapshot, validate_query
from hopbraid.retrieval.facts import Rule, fact
from hopbraid.retrieval.routes import discover


@dataclass(frozen=True)
class Identity:
    workspace: str
    actor: str
    grants: frozenset[str]


class PlanRequest(Record):
    goal: Text
    tools: tuple[Capability, ...] = Field(min_length=1, max_length=128)
    known: tuple[FieldClaim, ...] = Field(max_length=32)
    target: FieldClaim

    @model_validator(mode="after")
    def scoped(self) -> Self:
        validate_query(self.goal)
        if any(t.workspace != self.workspace for t in self.tools):
            raise ValueError("mixed tool scopes")
        if any(
            f.workspace != self.workspace or fact(f) is None for f in (*self.known, self.target)
        ):
            raise ValueError("declared scoped facts required")
        return self


class Compiled(Record):
    actor: Name
    plan: Plan
    operations: dict[str, Text]
    ranked: tuple[Text, ...]


def compile_plan(request: PlanRequest, identity: Identity) -> Compiled:
    """Rank declared reads and retain only dependency-supported graph steps."""
    if identity.workspace != request.workspace or not identity.actor.strip():
        raise PermissionError("workspace denied")
    snapshot = Snapshot.authorized(
        [t for t in request.tools if t.effect == "read"], request.workspace, identity.grants
    )
    docs = snapshot.documents()
    ranked = [h.key for h in BM25(docs).rank(request.goal)]
    ranked.extend(sorted(set(docs) - set(ranked)))
    caps = {t.capability_id: t for t in snapshot.tools}
    rules = {k: r for k in ranked if (r := Rule.read(caps[k])) is not None}
    known = frozenset(map(fact, request.known))
    target = fact(request.target)
    route = discover(target, known, rules, None, depth=4)
    scope = {"workspace": request.workspace, "schema_version": "1"}
    operations = {}
    steps = []
    sources = {}
    # Forward reachability can include prerequisites of an impossible alternative.
    # Trace all contributing reads backwards, keeping competing evidence intact.
    needed = {target}
    contributing = []
    for key in reversed(route.producers):
        if rules[key].gives & needed:
            contributing.append(key)
            needed.update(rules[key].needs - known)
    for i, key in enumerate(reversed(contributing), 1):
        op = f"step-{i}"
        deps = sorted({p for need in rules[key].needs - known for p in sources[need]})
        steps.append(
            Step(**scope, key=op, capability_revision=caps[key].revision, requires=tuple(deps))
        )
        operations[op] = key
        for value in rules[key].gives:
            sources.setdefault(value, []).append(op)
    reason = "declared read dependencies"
    if not steps:
        if target in known:
            reason = "already supplied"
            steps.append(
                Step(**scope, key="input", capability_revision=request.target.digest("input"))
            )
        else:
            reason = "search limit" if route.truncated else "missing producer"
            steps.append(Step(**scope, key="need", missing=(request.target.path,)))
    plan = Plan(
        **scope,
        steps=tuple(steps),
        definition_id=request.digest("compile"),
        catalog_digest=snapshot.digest,
        reason=reason,
    )
    return Compiled(
        **scope, actor=identity.actor, plan=plan, operations=operations, ranked=tuple(ranked)
    )


LOCAL = Identity("demo", "local", frozenset({"demo.read"}))


def plan_json(payload: bytes, identity: Identity = LOCAL) -> str:
    if len(payload) > 65536:
        raise ValueError("request too large")
    return compile_plan(PlanRequest.model_validate_json(payload), identity).canonical()
