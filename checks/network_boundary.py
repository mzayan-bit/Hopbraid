"""macOS process isolation experiment. This does not certify application offline mode."""

import errno
import socket
import subprocess
import sys
from pathlib import Path

SANDBOX = Path("/usr/bin/sandbox-exec")
PROFILE = "(version 1)(allow default)(deny network*)"


def probe(port: int) -> None:
    import runpy

    # Exercise the same worker that attempts the connection.
    runpy.run_path(str(Path(__file__).with_name("local_session.py")), run_name="__main__")

    from hopbraid.contracts.base import Record

    local = Record(workspace="fixture", schema_version="1")
    if Record.model_validate_json(local.canonical()) != local:
        raise RuntimeError("local validation unavailable")
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=2) as connection:
            connection.sendall(b"control")
    except PermissionError as exc:
        if exc.errno not in (errno.EPERM, errno.EACCES):
            raise
        print("denied")
    else:
        print("connected")


def check() -> None:
    if not SANDBOX.is_file():
        raise SystemExit("macOS sandbox unavailable. No isolation claim.")
    with socket.socket() as receiver:
        receiver.bind(("127.0.0.1", 0))
        receiver.listen()
        receiver.settimeout(1)
        command = [
            sys.executable,
            "-I",
            str(Path(__file__).resolve()),
            str(receiver.getsockname()[1]),
        ]
        isolated = [str(SANDBOX), "-p", PROFILE, *command]
        for invocation, expected in [
            (command, "connected"),
            (isolated, "denied"),
            (isolated, "denied"),
            (command, "connected"),
        ]:
            result = subprocess.run(
                invocation, capture_output=True, text=True, timeout=30, check=True
            )
            if result.stdout.splitlines()[-1:] != [expected]:
                raise RuntimeError("unexpected process outcome")
            try:
                stream, _ = receiver.accept()
            except TimeoutError:
                if expected != "denied":
                    raise
            else:
                with stream:
                    stream.settimeout(1)
                    if expected != "connected" or stream.recv(64) != b"control":
                        raise RuntimeError("unexpected traffic")
            print("receiver verified", expected)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        probe(int(sys.argv[1]))
    else:
        check()
