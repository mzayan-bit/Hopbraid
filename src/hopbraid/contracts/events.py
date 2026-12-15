"""Minimal append-only trace contract for persisted run histories."""

from collections.abc import Iterable
from typing import Literal

from pydantic import AwareDatetime, PositiveInt

from .base import Digest, Name, Record


class RunEvent(Record):
    run_id: Name
    actor: Name
    plan_id: Digest
    sequence: PositiveInt
    recorded_at: AwareDatetime
    kind: Literal[
        "started", "observed", "revised", "waiting", "resumed", "finished", "failed", "cancelled"
    ]
    step: Name | None = None
    evidence: tuple[Digest, ...] = ()

    @property
    def event_id(self) -> str:
        return f"{self.workspace}/{self.run_id}/{self.sequence}"


def validate_history(events: Iterable[RunEvent]) -> None:
    """Validate a full prefix, including unfinished runs, without executing anything."""
    previous = None
    for position, event in enumerate(events, 1):
        if event.sequence != position:
            raise ValueError("out of sequence")
        if previous is None:
            if event.kind != "started":
                raise ValueError("missing start")
        else:
            if (previous.workspace, previous.run_id) != (event.workspace, event.run_id):
                raise ValueError("mixed runs")
            if previous.kind in {"finished", "failed", "cancelled"} or event.kind == "started":
                raise ValueError("unexpected event after start or termination")
            if (previous.plan_id != event.plan_id) != (event.kind == "revised"):
                raise ValueError("plan change requires a revision event")
        previous = event
    if previous is None:
        raise ValueError("empty history")
