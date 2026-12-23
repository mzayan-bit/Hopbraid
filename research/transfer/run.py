"""Frozen pilot. Single local writer, durable starts and terminal observations."""

import fcntl
import json
import sqlite3
from contextlib import closing
from time import monotonic

from checks.ollama_local import request, server
from hopbraid.demo.gateway import MODEL, Budget
from hopbraid.demo.world import GOALS

from .freeze import PRIVATE, checksum, verify
from .methods import investigate
from .protocol import DIGEST, assignment, prompt, query
from .receiver import Receiver

LOCK = "0d74c3763caff44f69105878e8cc8bf19ac8afca5f073382a89c6b939417cb4b"


def load():
    if verify() != LOCK:
        raise ValueError("wrong pilot")
    bundle = json.loads((PRIVATE / "bundle.json").read_bytes())
    worlds = {(w["cluster"], w["variant"]): w for w in bundle["worlds"]}
    if list(map(tuple, bundle["order"])) != list(assignment()) or set(GOALS) & {
        w["public"]["goal"] for w in worlds.values()
    }:
        raise ValueError("assignment or split drift")
    return worlds


def attempt(world, seed, arm):
    budget = Budget()
    public = world["public"]
    receiver = Receiver(
        public["visible"], world["catalog"], world["service"], world["records"], budget
    )
    text = None
    try:
        text = query(public, seed, budget)
        report = investigate(public, text, arm, receiver.search, receiver.probe, receiver.read)
        budget.remaining()
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
        report = {"status": "failed", "error": type(exc).__name__}
    return {
        "report": report,
        "prompt": prompt(public),
        "query": text,
        "inputs": budget.inputs,
        "outputs": budget.outputs,
        "calls": receiver.calls,
        "reads": receiver.reads,
        "seconds": round(monotonic() - budget.start, 6),
    }


def record(db, i, cell, execute):
    row = db.execute("SELECT cell,result FROM attempts WHERE id=?", (i,)).fetchone()
    if row:
        if row[0] != json.dumps(cell):
            raise ValueError("order changed")
        if row[1] is not None:
            return
        result = {"report": {"status": "interrupted"}, "calls": [], "reads": []}
    else:
        with db:
            db.execute("INSERT INTO attempts(id,cell) VALUES(?,?)", (i, json.dumps(cell)))
        result = execute()
    payload = json.dumps(result, sort_keys=True)
    with db:
        db.execute(
            "UPDATE attempts SET result=?,digest=? WHERE id=? AND result IS NULL",
            (payload, checksum(payload.encode()), i),
        )


def main():
    worlds = load()
    with (
        (PRIVATE / "worker.lock").open("a") as lock,
        closing(sqlite3.connect(PRIVATE / "pilot.db")) as db,
    ):
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        db.execute(
            "CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY,cell TEXT UNIQUE,result TEXT,digest TEXT)"
        )
        if db.execute("SELECT count(result) FROM attempts").fetchone()[0] == 384:
            return
        with server():
            if (
                request("version")["version"] != "0.40.19"
                or {m["name"]: m["digest"] for m in request("tags")["models"]}[MODEL] != DIGEST
            ):
                raise ValueError("provider drift")
            for i, cell in enumerate(assignment(), 1):
                cluster, v, seed, arm = cell
                from functools import partial

                record(db, i, cell, partial(attempt, worlds[cluster, v], seed, arm))
                if i % 8 == 0:
                    print(i, flush=True)


if __name__ == "__main__":
    main()
