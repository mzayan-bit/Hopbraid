"""Exercise journal isolation through HTTP without starting any model or external service."""

import asyncio
import http.client
import io
import json
import sqlite3
from contextlib import closing, redirect_stderr
from http.server import HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from checks import studio_server
from hopbraid.demo.studio import investigate
from hopbraid.demo.world import GOALS

MARKER = "PRIVATE-SYNTHETIC-ONLY"


def request(port, payload=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
    try:
        if payload is None:
            conn.request("GET", "/missing?query=" + MARKER)
        else:
            conn.request("POST", "/api/studio", json.dumps(payload), {"X-Hopbraid": "studio"})
        res = conn.getresponse()
        return res.status, res.read()
    finally:
        conn.close()


def exercise(path, port):
    rows = asyncio.run(investigate(path, GOALS[0], "D"))
    run = rows[0]["event"]["run_id"]
    status, raw = request(port, {"run": run})
    if status != 200 or json.loads(raw) != rows:
        raise RuntimeError("missing positive control")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "UPDATE demo_events SET event=json_set(event,'$.workspace',?) WHERE run=?",
            (MARKER, run),
        )
    for payload in (
        {"run": run},
        {"run": run, "answer": 5},
        {"run": run, "workspace": MARKER},
        {"goal": "deployment", "variant": "C", "fresh": run},
        {"goal": "deployment", "variant": "C", "parent": run},
    ):
        status, raw = request(port, payload)
        if status != 400 or MARKER.encode() in raw or run.encode() in raw:
            raise RuntimeError("foreign journal leaked")
    if request(port, {"recent": True}) != (200, b"[]") or request(port)[0] != 404:
        raise RuntimeError("unexpected journal index or route")
    with closing(sqlite3.connect(path)) as db:
        if db.execute("SELECT count(*) FROM demo_events").fetchone()[0] != len(rows):
            raise RuntimeError("denied operation changed history")


def main():
    logs = io.StringIO()
    with (
        TemporaryDirectory() as d,
        HTTPServer(("127.0.0.1", 0), studio_server.Handler) as server,
        redirect_stderr(logs),
    ):
        original = studio_server.DB
        studio_server.DB = Path(d) / "scope.sqlite"
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            exercise(studio_server.DB, server.server_port)
        finally:
            server.shutdown()
            worker.join()
            studio_server.DB = original
    if MARKER in logs.getvalue():
        raise RuntimeError("diagnostic leaked request data")
    print("Verified local playback, five scope denials, journal index and access-log canary")


if __name__ == "__main__":
    main()
