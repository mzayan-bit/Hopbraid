"""Compile a goal against eight synthetic investigations and record scoped read evidence."""

from pathlib import Path
from secrets import token_bytes

from hopbraid.contracts.workflow import Plan, Step
from hopbraid.retrieval.bm25 import BM25
from hopbraid.runtime.branches import MissingEvidence, Read, schedule
from hopbraid.runtime.egress import Level, Policy
from hopbraid.runtime.journal import Journal, digest, encode, playback

from .lookup import gather, locate, requirement
from .world import GOALS, fixture

BASE = {"workspace": "demo", "schema_version": "1"}


async def investigate(db: Path, goal: str, variant: str, *, mode="pause"):
    if mode not in ("pause", "proposal"):
        raise ValueError("unsupported handling")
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
    need = requirement(brief)
    route = locate(service, need)
    resolutions = {}
    # Each edge is also the sole source of its argument at invocation time.
    edges = {
        "source": {},
        "logs": {"revision": ("source", "revision")},
        "remote": {"project": ("source", "project")},
        "summary": {"message": ("remote", "message")},
    }
    if mode == "proposal":
        del edges["remote"], edges["summary"]
    if not direct:
        if route.searched:
            edges["discover"] = {"project": ("source", "project")}
        edges["resolve"] = {
            "reference": ("source", "reference"),
            "available": ("discover" if route.searched else "source", "resolver"),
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
                return {"resolver": bool(route.producers), "tools": list(route.producers)}
            if key == "resolve":
                result = gather(service, need, route, log)
                resolutions[key] = result.model_dump(mode="json")
                if result.value is None:
                    raise MissingEvidence
                return {"number": result.value}
            if key == "read":
                return {"issue": service.read(args["number"])}
            if key == "report" and args["issue"]["revision"] == args["revision"]:
                return {"owner": args["issue"]["owner"], "title": args["issue"]["title"]}
            raise ValueError("unavailable evidence")

        return call

    for key, bindings in edges.items():
        rev = digest("studio/v1/" + key)
        missing = ("project number",) if key == "resolve" and not route.producers else ()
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
        definition_id=digest(case + mode),
        catalog_digest=digest(encode(brief)),
        reason="synthetic read plan",
        steps=tuple(steps),
    )
    # Persist only the matched fixture goal, never the user's arbitrary search text.
    log = Journal(
        db,
        {
            "mode": mode,
            "case": case,
            "goal": brief["goal"],
            "synthetic": True,
            "plan": plan.plan_id,
        },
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
                "resolution": resolutions.get(key),
                "revision": step.capability_revision,
            },
        )

    outcomes = await schedule(plan, reads, lambda _: grants, record)
    unresolved = any(o.status == "unresolved" for o in outcomes.values())
    state = outcomes["report"].status
    data = {
        "status": state,
        "requirement": need.model_dump(mode="json") if unresolved else None,
        "findings": {key: o.result for key, o in outcomes.items() if o.status == "completed"},
    }
    if mode == "proposal" and (unresolved or state == "completed"):
        data["status"] = "proposed"
        data["recommendation"] = (
            need.question
            if unresolved
            else "Review the cited issue and owner locally. External sharing remains denied."
        )
        kind = "finished"
    else:
        kind = "finished" if state == "completed" else "waiting" if unresolved else "failed"
    log.append(kind, "outcome", data)
    return playback(db, log.run)


def clarify(db: Path, run: str, number: int, *, actor: str, readers: frozenset[str]):
    """Resume only synthetic read fixtures after a host-authorized human supplies a fact."""
    from hopbraid.runtime.journal import complete_waiting

    if actor not in readers or type(number) is not int:
        raise PermissionError("authorized local answer required")
    rows = playback(db, run)
    config = rows[0]["data"]
    last = rows[-1]
    if config.get("mode") != "pause" or last["event"]["kind"] != "waiting":
        raise ValueError("not awaiting clarification")
    service = fixture(config["case"])
    brief = service.brief
    if (
        number not in brief["candidates"]
        or last["data"]["requirement"] != requirement(brief).model_dump(mode="json")
        or last["data"]["findings"]["logs"]["revision"] != brief["revision"]
    ):
        raise ValueError("stale or incompatible answer")
    issue = service.read(number)
    if not issue or issue["project"] != brief["project"] or issue["revision"] != brief["revision"]:
        raise ValueError("contradictory result")
    events = [
        (
            "resumed",
            "answer",
            {
                "bindings": {},
                "status": "completed",
                "result": {"number": number},
                "requirement": last["data"]["requirement"],
            },
        ),
        (
            "observed",
            "assisted-read",
            {
                "bindings": {"number": ["answer", "number"]},
                "arguments": {"number": number},
                "status": "completed",
                "result": {"issue": issue},
            },
        ),
        (
            "finished",
            "assisted-report",
            {
                "bindings": {"issue": ["assisted-read", "issue"]},
                "arguments": {"issue": issue},
                "status": "completed",
                "assisted": True,
                "result": {"owner": issue["owner"], "title": issue["title"]},
            },
        ),
    ]
    complete_waiting(db, rows, actor, events)
    return playback(db, run)
