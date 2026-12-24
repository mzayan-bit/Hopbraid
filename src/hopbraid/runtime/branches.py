"""Run independent read branches of a validated plan under host-supplied grants."""

import asyncio
from collections.abc import Awaitable, Callable
from copy import deepcopy
from dataclasses import dataclass
from typing import Literal

from hopbraid.contracts.workflow import Plan, Step


class MissingEvidence(Exception):
    """A trusted read completed without enough evidence for downstream calls."""


@dataclass(frozen=True)
class Read:
    workspace: str
    grants: frozenset[str]
    invoke: Callable[[dict[str, dict]], Awaitable[dict]]


@dataclass(frozen=True)
class Outcome:
    status: Literal["completed", "blocked", "unresolved", "denied", "failed"]
    result: dict | None = None
    reason: str = ""


async def schedule(
    plan: Plan,
    reads: dict[str, Read],
    authorize: Callable[[Step], frozenset[str]],
    record: Callable[[Step, Outcome], None],
    *,
    retained: dict[str, Outcome] | None = None,
    budget=None,
    concurrency: int = 4,
    timeout: float = 10,
):
    """One task per node. A dependent observes only its completed direct parents."""
    if not 1 <= concurrency <= 16 or len(plan.steps) > 256 or not 0 < timeout <= 180:
        raise ValueError("invalid read limits")
    slots = asyncio.Semaphore(concurrency)
    completed = {s.key: asyncio.Event() for s in plan.steps}
    results: dict[str, Outcome] = {}

    async def attempt(step):
        for parent in step.requires:
            await completed[parent].wait()
        if any(results[p].status != "completed" for p in step.requires):
            return Outcome("blocked", reason="dependency unavailable")
        if step.missing:
            return Outcome("unresolved", reason="missing requirement")
        read = reads.get(step.capability_revision)
        if not read or read.workspace != step.workspace or not read.grants:
            return Outcome("denied", reason="unavailable read")
        async with slots:
            if not read.grants <= authorize(step):
                return Outcome("denied", reason="missing permission")
            if retained and step.key in retained:
                return deepcopy(retained[step.key])
            if budget is not None and not budget.claim(step.workspace):
                return Outcome("blocked", reason="call budget exhausted")
            try:
                async with asyncio.timeout(timeout):
                    data = await read.invoke(
                        {k: deepcopy(results[k].result) for k in step.requires}
                    )
                if not isinstance(data, dict):
                    return Outcome("failed", reason="invalid response")
                return Outcome("completed", data)
            except MissingEvidence:
                return Outcome("unresolved", reason="missing or conflicting evidence")
            except PermissionError:
                return Outcome("denied", reason="policy denied")
            except TimeoutError:
                return Outcome("failed", reason="timeout")
            except Exception:  # noqa: BLE001 - isolate adapter errors without logging payloads
                return Outcome("failed", reason="read failed")

    async def dispatch(step):
        result = await attempt(step)
        record(step, result)
        results[step.key] = result
        completed[step.key].set()

    async with asyncio.TaskGroup() as tasks:
        for step in plan.steps:
            tasks.create_task(dispatch(step))
    return results
