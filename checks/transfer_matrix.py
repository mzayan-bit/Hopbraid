"""Verify policy decisions at a real loopback receiver with synthetic inputs only."""

import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

from hopbraid.adapters.generation import Endpoint, Provider, generate
from hopbraid.runtime.egress import Level, Mode, Policy, Route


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
            for name, level, secret in [
                ("events", Level.PUBLIC, False),
                (marker, Level.PUBLIC, False),
                ("tool", None, False),
                ("tool", Level.CONFIDENTIAL, False),
                ("tool", Level.PUBLIC, True),
                ("tool", Level.PUBLIC, False),
            ]:
                try:
                    policy.send(routes, name, level, marker.encode(), contains_secret=secret)
                except PermissionError:
                    continue
                raise RuntimeError("unexpected permission")
        if len(received) != start:
            raise RuntimeError("retry or fallback escaped")
        try:
            policy.send(routes, "tool", Level.PUBLIC, b"public")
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
        print(mode.value, count, "authorized requests received")
    send(b"after")
    if (
        received[:3] != [b"before", b"public", b"public"]
        or received[-1] != b"after"
        or b"[REDACTED]" not in received[-2]
        or marker in repr((received, audit))
    ):
        raise RuntimeError("receiver or audit privacy failure")
    if (
        sum(a.decision == "denied" for a in audit) != 39
        or sum(a.decision == "delivered" for a in audit) != 3
    ):
        raise RuntimeError("audit mismatch")


def main():
    received = []

    class Receiver(BaseHTTPRequestHandler):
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
