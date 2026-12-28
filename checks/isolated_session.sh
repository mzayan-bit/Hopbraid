#!/bin/sh
# Use an already-built local image. No network, published ports or host mounts.
set -eu
image=${1:?supply the local Studio image ID}
docker run --rm -i --pull never --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges:true --tmpfs /tmp:rw,nosuid,nodev,noexec,size=32m \
    "$image" .venv/bin/python -I -c '
import errno, socket, sys
from pathlib import Path
# Docker Desktop may list dormant tunnel interfaces. Require IFF_UP only on lo.
active = {name for _, name in socket.if_nameindex()
          if int((Path("/sys/class/net") / name / "flags").read_text(), 16) & 1}
if active != {"lo"}:
    raise SystemExit("unexpected network interface")
# UDP connect selects a route without sending a datagram.
for family, address in [(socket.AF_INET, "192.0.2.1"), (socket.AF_INET6, "2001:db8::1")]:
    try:
        with socket.socket(family, socket.SOCK_DGRAM) as probe:
            probe.connect((address, 443))
    except OSError as error:
        if error.errno not in (errno.ENETUNREACH, errno.EAFNOSUPPORT):
            raise
    else:
        raise SystemExit("unexpected outbound route")
print("Only loopback active, no IPv4 or IPv6 test route")
exec(compile(sys.stdin.buffer.read(), "checks/local_session.py", "exec"))
' < checks/local_session.py
