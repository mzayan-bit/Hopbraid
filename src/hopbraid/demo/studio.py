"""Compile a goal against eight synthetic investigations and record scoped read evidence."""

from dataclasses import replace
from pathlib import Path
from secrets import token_bytes

from hopbraid.contracts.workflow import Plan, Step
from hopbraid.retrieval.bm25 import BM25
from hopbraid.runtime.branches import MissingEvidence, Outcome, Read
from hopbraid.runtime.budget import Budget
from hopbraid.runtime.egress import Level, Policy
from hopbraid.runtime.journal import Journal, digest, encode, playback
from hopbraid.runtime.planning import STRATEGIES, interpret

from .lookup import gather, locate, requirement
from .world import GOALS, fixture

BASE = {"workspace": "demo", "schema_version": "1"}


class Ineligible(ValueError):
    """A safe, fixed explanation for the local workbench."""


def demo_grants():
    return frozenset({"demo.read"})


async def investigate(
    db: Path,
    goal: str,
    variant: str,
    *,
    mode="pause",
    strategy="hybrid",
    policy="targeted",
    pause=False,
    parent=None,
    preferred=None,
    fresh=None,
    authority=demo_grants,
    call_limit=12,
):
    if type(call_limit) is not int or not 1 <= call_limit <= 12:
        raise ValueError("invalid call limit")
    if (
        strategy not in STRATEGIES
        or policy not in ("immediate", "targeted")
        or type(pause) is not bool
    ):
        raise ValueError("invalid planning configuration")
    if pause and (mode == "proposal" or parent):
        raise ValueError("cannot pause this run")
    checkpoint = None
    if fresh is not None and (parent is not None or pause):
        raise Ineligible("Choose either fresh execution or checkpoint reuse.")
    origin = parent if parent is not None else fresh
    if origin is not None:
        if not isinstance(origin, str) or not origin or not db.is_file():
            raise Ineligible("Source run is unavailable.")
        history = studio_history(db, origin)
        config = history[0]["data"]
        if parent is not None and (
            history[-1]["event"]["step"] != "checkpoint"
            or history[-1]["event"]["kind"] != "waiting"
        ):
            raise Ineligible("Checkpoint reuse requires a run paused after source.")
        goal, variant, mode = config["goal"], config["case"][-1], config["mode"]
        if parent is not None and "call_limit" in config:
            call_limit = min(call_limit, Budget(db, "demo", origin).balance()[0])
            if not call_limit:
                raise Ineligible("Source budget exhausted. Run fresh.")
        if fresh is not None:
            strategy, policy = config["strategy"], config["policy"]
    if "demo.read" not in authority():
        raise PermissionError("current read permission required")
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
    hidden = not direct and not visible and policy == "targeted"

    def search():
        found = locate(service, need)
        if preferred in found.producers:
            return replace(
                found, producers=tuple(sorted(found.producers, key=lambda k: k != preferred))
            )
        return found

    route = (
        search()
        if policy == "targeted" and not pause and (strategy == "complete" or not hidden)
        else None
    )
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
        if hidden:
            edges["discover"] = {"project": ("source", "project")}
        edges["resolve"] = {
            "reference": ("source", "reference"),
            "available": ("discover" if hidden else "source", "resolver"),
        }
    edges["read"] = {"number": ("source", "reference") if direct else ("resolve", "number")}
    edges["report"] = {"issue": ("read", "issue"), "revision": ("logs", "revision")}
    grants = frozenset(["demo.read"])
    steps = []
    reads = {}
    arguments = {}

    def bind(key):
        async def call(deps):
            nonlocal route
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
                if route is None:
                    route = search()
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
        rev = digest("studio/v2/" + key + encode(bindings) + (policy if key == "resolve" else ""))
        missing = (
            ("project number",)
            if key == "resolve"
            and (not hidden or strategy == "complete")
            and (not route or not route.producers)
            else ()
        )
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
    if parent:
        prior = Plan.model_validate_json(encode(history[-1]["data"]["snapshot"]))
        if prior.definition_id != plan.definition_id or prior.catalog_digest != plan.catalog_digest:
            raise Ineligible("Source catalog or definition changed. Run fresh.")
        if prior.plan_id != history[-1]["event"]["plan_id"]:
            raise Ineligible("Checkpoint plan identity changed. Run fresh.")
        source = {k: brief[k] for k in ("project", "reference", "revision", "namespace")} | {
            "resolver": visible
        }
        expected = {
            "source": ({}, source),
            "logs": ({"revision": brief["revision"]}, {"revision": brief["revision"]}),
        }
        cached = {}
        for row in history:
            key = row["event"]["step"]
            if key in ("source", "logs") and row["data"]["status"] == "completed":
                if (row["data"]["arguments"], row["data"]["result"]) != expected[key]:
                    raise Ineligible("Checkpoint evidence changed. Run fresh.")
                cached[key] = Outcome("completed", row["data"]["result"])
                arguments[key] = row["data"]["arguments"]
        checkpoint = (prior, cached)
    # Persist only the matched fixture goal, never the user's arbitrary search text.
    log = Journal(
        db,
        {
            "strategy": strategy,
            "call_limit": call_limit,
            "policy": policy,
            "parent": parent,
            "fresh_from": fresh,
            "definition": plan.definition_id,
            "source_length": len(history) if origin else None,
            "source_digest": digest(encode({"history": history})) if origin else None,
            "mode": mode,
            "case": case,
            "goal": brief["goal"],
            "synthetic": True,
            "plan": plan.plan_id,
        },
    )

    budget = Budget(db, "demo", log.run).start(call_limit)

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

    def revision(current, diff, cached):
        log.plan = current.plan_id
        log.append(
            "revised",
            "plan-stage",
            {"snapshot": current.model_dump(mode="json"), "diff": diff, "reused": cached},
        )

    current, outcomes = await interpret(
        plan,
        strategy,
        reads,
        lambda _: authority(),
        record,
        revision,
        checkpoint=checkpoint,
        budget=budget,
        pause=pause,
    )
    if pause:
        log.append(
            "waiting",
            "checkpoint",
            {"snapshot": current.model_dump(mode="json"), "status": "paused"},
        )
        return playback(db, log.run)
    unresolved = any(o.status == "unresolved" for o in outcomes.values())
    state = outcomes["report"].status
    data = {
        "status": state,
        "remaining_calls": budget.balance()[0],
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
    if (
        config.get("mode") != "pause"
        or last["event"]["kind"] != "waiting"
        or not last["data"].get("requirement")
    ):
        raise ValueError("not awaiting clarification")
    service = fixture(config["case"])
    brief = service.brief
    if (
        number not in brief["candidates"]
        or last["data"]["requirement"] != requirement(brief).model_dump(mode="json")
        or last["data"]["findings"]["logs"]["revision"] != brief["revision"]
    ):
        raise ValueError("stale or incompatible answer")
    if "call_limit" in config and not Budget(db, "demo", run).claim("demo"):
        raise Ineligible("Read budget exhausted. Start a new run.")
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


def studio_history(db: Path, run: str):
    """The fixed demo service may only expose its own synthetic local records."""
    rows = playback(db, run)
    config = rows[0]["data"]
    if (
        config.get("synthetic") is not True
        or "strategy" not in config
        or any(
            row["event"]["workspace"] != "demo" or row["event"]["actor"] != "local" for row in rows
        )
    ):
        raise PermissionError("not a local Studio history")
    return rows


def source_history(db: Path, child: str):
    """Retrieve exactly the prefix observed when a branch or fresh execution was created."""
    config = studio_history(db, child)[0]["data"]
    run = config.get("parent") or config.get("fresh_from")
    count = config.get("source_length")
    if not run or type(count) is not int or count < 1:
        raise Ineligible("No verified source prefix was recorded.")
    prefix = studio_history(db, run)[:count]
    if len(prefix) != count or digest(encode({"history": prefix})) != config.get("source_digest"):
        raise Ineligible("Source history does not match its recorded digest.")
    return prefix


def recent(db: Path):
    """List local Studio runs only, without exposing payloads or raw goal text."""
    import sqlite3
    from contextlib import closing

    if not db.is_file():
        return []
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as con:
        runs = con.execute(
            "SELECT run FROM demo_events WHERE seq=1 ORDER BY rowid DESC LIMIT 30"
        ).fetchall()
    items = []
    for (run,) in runs:
        try:
            rows = studio_history(db, run)
        except PermissionError:
            continue
        config = rows[0]["data"]
        items.append(
            {
                "run": run,
                "case": config["case"],
                "strategy": config["strategy"],
                "state": rows[-1]["event"]["kind"],
                "events": len(rows),
                "outcome": rows[-1]["data"].get("status"),
                "parent": config.get("parent") or config.get("fresh_from"),
                "started": rows[0]["event"]["recorded_at"],
            }
        )
    return items
