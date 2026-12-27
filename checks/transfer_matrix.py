"""Verify policy decisions at a real loopback receiver with synthetic inputs only."""

import asyncio
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

from hopbraid.adapters.generation import Endpoint, Provider, generate
from hopbraid.adapters.openapi import local_get
from hopbraid.adapters.registry import Registry
from hopbraid.runtime.egress import Level, Mode, Policy, Route


async def lookup(port, policy, level, tag):
    path = "/lookup"
    op = {
        "operationId": "lookup",
        "parameters": [{"in": "query", "name": "tag", "schema": {"type": "string"}}],
        "responses": {"200": {"content": {"application/json": {}}}},
    }
    spec = {
        "openapi": "3.1.0",
        "servers": [{"url": f"http://127.0.0.1:{port}"}],
        "paths": {path: {"get": op}},
    }
    registry = Registry("lab")
    cap = registry.register(
        local_get(
            spec,
            workspace="lab",
            provider="fixture",
            permission="read",
            port=port,
            path=path,
            policy=policy,
            level=level,
        )
    )
    result = await registry.call(
        cap.capability_id, cap.revision, {"tag": tag}, grants=frozenset({"read"})
    )
    if result != {"found": True}:
        raise RuntimeError("GET response mismatch")


def exercise(port, received):
    audit = []
    marker = "PRIVATE-FIXTURE-CANARY"

    def send(raw):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            conn.request("POST", "/receive", raw)
            response = conn.getresponse()
            if response.status != 204:
                raise RuntimeError("receiver failed")
            response.read()
        finally:
            conn.close()

    def model(raw):
        send(raw)
        return {"choices": [{"finish_reason": "stop", "message": {"content": "ok"}}]}

    def outage(raw):
        raise TimeoutError("fixture offline")

    routes = {
        "tool": Route(send, frozenset(Level)),
        "events": Route(send, frozenset(Level), telemetry=True),
    }
    providers = {
        "host": Endpoint(Provider.COMPATIBLE, "fixture", model, True),
        "local": Endpoint(Provider.OLLAMA, "fixture", outage),
    }
    send(b"before")
    for mode in Mode:
        policy = Policy(mode, audit.append, credentials=lambda: (marker,))
        start = len(received)
        for _ in range(2):
            try:
                generate(policy, providers, "local", "private", Level.RESTRICTED)
            except TimeoutError:
                pass
            else:
                raise RuntimeError("model outage masked")
            for classification, tag in [
                (None, "public"),
                (Level.CONFIDENTIAL, "public"),
                (Level.PUBLIC, marker),
            ]:
                try:
                    asyncio.run(lookup(port, policy, classification, tag))
                except PermissionError:
                    continue
                raise RuntimeError("unexpected OpenAPI permission")
            # Isolate each denial so a second rule cannot mask a regression.
            for name, level, secret, raw in [
                ("events", Level.PUBLIC, False, b"public"),
                (marker, Level.PUBLIC, False, b"public"),
                ("tool", None, False, b"public"),
                ("tool", Level.CONFIDENTIAL, False, b"public"),
                ("tool", Level.PUBLIC, True, b"public"),
                ("tool", Level.PUBLIC, False, marker.encode()),
            ]:
                try:
                    policy.send(routes, name, level, raw, contains_secret=secret)
                except PermissionError:
                    continue
                raise RuntimeError("unexpected permission")
        if len(received) != start:
            raise RuntimeError("retry or fallback escaped")
        try:
            asyncio.run(lookup(port, policy, Level.PUBLIC, "public"))
        except PermissionError:
            if mode != Mode.OFFLINE:
                raise
        try:
            generate(policy, providers, "host", "public " + marker, Level.PUBLIC, secret_free=True)
        except PermissionError:
            if mode == Mode.HYBRID:
                raise
        count = len(received) - start
        if count != {Mode.OFFLINE: 0, Mode.LOCAL: 1, Mode.HYBRID: 2}[mode]:
            raise RuntimeError("unexpected receiver count")
        telemetry = [a.decision for a in audit if a.mode == mode.value and a.purpose == "telemetry"]
        if telemetry != ["denied", "denied"]:
            raise RuntimeError("telemetry retry missing from audit")
        print(mode.value, count, "authorized requests received")
    send(b"after")
    if (
        received[:3] != [b"before", b"/lookup?tag=public", b"/lookup?tag=public"]
        or received[-1] != b"after"
        or b"[REDACTED]" not in received[-2]
        or marker in repr((received, audit))
    ):
        raise RuntimeError("receiver or audit privacy failure")
    if (
        sum(a.decision == "denied" for a in audit) != 57
        or sum(a.decision == "delivered" for a in audit) != 3
    ):
        raise RuntimeError("audit mismatch")


def main():
    received = []

    class Receiver(BaseHTTPRequestHandler):
        def do_GET(self):
            received.append(self.path.encode())
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"found":true}')

        def do_POST(self):
            received.append(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(204)
            self.end_headers()

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), Receiver) as service:
        worker = Thread(target=service.serve_forever, daemon=True)
        worker.start()
        try:
            exercise(service.server_port, received)
        finally:
            service.shutdown()
            worker.join()


if __name__ == "__main__":
    main()
