"""Single-writer local demo runs. Playback has no dispatch dependencies."""

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from hopbraid.contracts.events import RunEvent, validate_history


def encode(data: dict) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


class Journal:
    def __init__(self, path: Path, config: dict):
        self.path = path
        self.run = uuid4().hex
        self.plan = digest(encode(config))
        self.events: list[RunEvent] = []
        self.append("started", "goal", config)

    def append(self, kind: str, step: str, data: dict):
        payload = encode(data)
        event = RunEvent(
            schema_version="1",
            workspace="demo",
            actor="local",
            run_id=self.run,
            sequence=len(self.events) + 1,
            plan_id=self.plan,
            recorded_at=datetime.now(UTC),
            kind=kind,
            step=step,
            evidence=(digest(payload),),
        )
        validate_history([*self.events, event])
        db = sqlite3.connect(self.path)
        try:
            with db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS demo_events(run TEXT,seq INTEGER,event TEXT,payload TEXT,PRIMARY KEY(run,seq))"
                )
                db.execute(
                    "INSERT INTO demo_events VALUES(?,?,?,?)",
                    (self.run, event.sequence, event.canonical(), payload),
                )
        finally:
            db.close()
        self.events.append(event)
        return event.sequence


def playback(path: Path, run: str):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        rows = db.execute(
            "SELECT seq,event,payload FROM demo_events WHERE run=? ORDER BY seq", (run,)
        ).fetchall()
    finally:
        db.close()
    events = [RunEvent.model_validate_json(e) for _, e, _ in rows]
    validate_history(events)
    result = []
    for event, (seq, _, payload) in zip(events, rows, strict=True):
        if event.run_id != run or seq != event.sequence or event.evidence != (digest(payload),):
            raise ValueError("inconsistent recorded evidence")
        result.append({"event": event.model_dump(mode="json"), "data": json.loads(payload)})
    return result


def complete_waiting(path: Path, rows: list[dict], actor: str, events: list[tuple[str, str, dict]]):
    """Atomically publish a read-only continuation against a specific waiting prefix."""
    if not events or events[0][0] != "resumed" or events[-1][0] != "finished":
        raise ValueError("expected a complete continuation")
    history = [RunEvent.model_validate_json(encode(r["event"])) for r in rows]
    validate_history(history)
    last = history[-1]
    if last.kind != "waiting":
        raise ValueError("run is not waiting")
    db = sqlite3.connect(path)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            if playback(path, last.run_id) != rows:
                raise ValueError("stale continuation")
            for kind, step, data in events:
                payload = encode(data)
                event = RunEvent(
                    schema_version="1",
                    workspace=last.workspace,
                    actor=actor,
                    run_id=last.run_id,
                    sequence=len(history) + 1,
                    plan_id=last.plan_id,
                    recorded_at=datetime.now(UTC),
                    kind=kind,
                    step=step,
                    evidence=(digest(payload),),
                )
                history.append(event)
                db.execute(
                    "INSERT INTO demo_events VALUES(?,?,?,?)",
                    (last.run_id, event.sequence, event.canonical(), payload),
                )
            validate_history(history)
    finally:
        db.close()
