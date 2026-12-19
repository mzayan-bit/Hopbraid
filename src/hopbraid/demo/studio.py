"""Compile a goal against eight synthetic investigations and record scoped read evidence."""

from pathlib import Path
from secrets import token_bytes

from hopbraid.contracts.workflow import Plan, Step
from hopbraid.retrieval.bm25 import BM25
from hopbraid.runtime.branches import Read, schedule
from hopbraid.runtime.egress import Level, Policy
from hopbraid.runtime.journal import Journal, digest, encode, playback

from .world import GOALS, fixture

BASE = {"workspace": "demo", "schema_version": "1"}


async def investigate(db: Path, goal: str, variant: str):
    if variant not in ("A", "B", "C", "D") or not isinstance(goal, str):
        raise ValueError("invalid investigation")
    ranked = BM25({str(i): g for i, g in enumerate(GOALS, 1)}).rank(goal)
    if not ranked:
        raise ValueError("no matching goal")
    case = ranked[0].key + variant
    service = fixture(case)
    brief = service.brief
    direct = brief["namespace"] == "project"
    visible = "resolve" in brief["tools"]
    catalog = brief["tools"] if visible else service.catalog()
    # Each edge is also the sole source of its argument at invocation time.
    edges = {
        "source": {},
        "logs": {"revision": ("source", "revision")},
        "remote": {"project": ("source", "project")},
        "summary": {"message": ("remote", "message")},
    }
    if not direct:
        if not visible:
            edges["discover"] = {"project": ("source", "project")}
        edges["resolve"] = {
            "reference": ("source", "reference"),
            "available": ("source" if visible else "discover", "resolver"),
        }
    edges["read"] = {"number": ("source", "reference") if direct else ("resolve", "number")}
    edges["report"] = {"issue": ("read", "issue"), "revision": ("logs", "revision")}
    grants = frozenset(["demo.read"])
    steps = []
    reads = {}
    arguments = {}

    def bind(key):
        async def call(deps):
            args = {name: deps[parent][field] for name, (parent, field) in edges[key].items()}
            arguments[key] = args
            if key == "source":
                return {k: brief[k] for k in ("project", "reference", "revision", "namespace")} | {
                    "resolver": visible
                }
            if key == "logs":
                return {"revision": args["revision"]}
            if key == "remote":
                # No transport is configured for this destination.
                Policy().send(
                    {}, "external", Level.RESTRICTED, token_bytes(32), contains_secret=True
                )
                raise RuntimeError("unexpected transfer")
            if key == "discover":
                return {"resolver": "resolve" in catalog, "tools": sorted(catalog)}
            if key == "resolve" and args["available"]:
                return {"number": service.directory[args["reference"]]}
            if key == "read":
                return {"issue": service.read(args["number"])}
            if key == "report" and args["issue"]["revision"] == args["revision"]:
                return {"owner": args["issue"]["owner"], "title": args["issue"]["title"]}
            raise ValueError("unavailable evidence")

        return call

    for key, bindings in edges.items():
        rev = digest("studio/v1/" + key)
        missing = ("project number",) if key == "resolve" and "resolve" not in catalog else ()
        steps.append(
            Step(
                **BASE,
                key=key,
                requires=tuple(dict.fromkeys(p for p, _ in bindings.values())),
                capability_revision=rev,
                missing=missing,
            )
        )
        reads[rev] = Read("demo", grants, bind(key))
    plan = Plan(
        **BASE,
        definition_id=digest(case),
        catalog_digest=digest(encode(brief)),
        reason="synthetic read plan",
        steps=tuple(steps),
    )
    # Persist only the matched fixture goal, never the user's arbitrary search text.
    log = Journal(
        db, {"case": case, "goal": brief["goal"], "synthetic": True, "plan": plan.plan_id}
    )

    def record(step, outcome):
        key = step.key
        log.append(
            "observed",
            key,
            {
                "status": outcome.status,
                "reason": outcome.reason,
                "arguments": arguments.get(key),
                "result": outcome.result,
                "bindings": edges[key],
                "missing": step.missing,
                "revision": step.capability_revision,
            },
        )

    outcomes = await schedule(plan, reads, lambda _: grants, record)
    state = outcomes["report"].status
    log.append(
        "finished" if state == "completed" else "waiting" if variant == "D" else "failed",
        "outcome",
        {"status": state},
    )
    return playback(db, log.run)
