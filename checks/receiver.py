"""Bracket denied synthetic transfers with positive controls at a real loopback receiver."""

import secrets
import socket

from hopbraid.runtime.egress import Level, Mode, Policy, Route


def check():
    marker = secrets.token_bytes(32)
    with socket.socket() as receiver:
        receiver.bind(("127.0.0.1", 0))
        receiver.listen()
        receiver.settimeout(0.5)

        def deliver(payload):
            with socket.create_connection(receiver.getsockname(), timeout=1) as conn:
                conn.sendall(payload)

        routes = {"test": Route(deliver, frozenset(Level))}

        def control():
            Policy().send(routes, "test", Level.PUBLIC, b"control")
            conn, _ = receiver.accept()
            with conn, conn.makefile("rb") as stream:
                if stream.read() != b"control":
                    raise RuntimeError("control mismatch")

        control()
        for mode, level, secret in [
            (Mode.OFFLINE, Level.PUBLIC, False),
            (Mode.LOCAL, Level.RESTRICTED, False),
            (Mode.HYBRID, Level.PUBLIC, True),
        ]:
            try:
                Policy(mode).send(routes, "test", level, marker, contains_secret=secret)
            except PermissionError:
                pass
            else:
                raise RuntimeError("expected denial")
        try:
            conn, _ = receiver.accept()
        except TimeoutError:
            pass
        else:
            conn.close()
            raise RuntimeError("unauthorized connection")
        control()
    print("Two controls received, three denials, zero unauthorized connections")


if __name__ == "__main__":
    check()
