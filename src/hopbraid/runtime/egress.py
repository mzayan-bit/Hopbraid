"""Host-owned allowlist for classified transfers to configured transports."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum

# Conservative markers, not a classifier. An unrecognized payload still needs host review.
CREDENTIAL = re.compile(
    rb"""(?ix)
    (?:authorization|proxy-authorization|cookie|api[-_ ]?key|access[-_ ]?token|password|client[-_ ]?secret)
    ["']?\s*[:=] | \bbearer\s+\S+ | -----BEGIN[ ](?:[A-Z0-9]+[ ])*PRIVATE[ ]KEY-----
    | [a-z][a-z0-9+.-]{0,20}://[^/:\s@]+:[^/\s@]+@
    """
)


class Mode(StrEnum):
    OFFLINE = "offline"
    LOCAL = "local-inference"
    HYBRID = "hybrid"


class Level(StrEnum):
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"


@dataclass(frozen=True)
class Route:
    deliver: Callable[[bytes], None]
    levels: frozenset[Level]
    inference: bool = False
    telemetry: bool = False


@dataclass(frozen=True)
class Transfer:
    mode: str
    classification: str
    purpose: str
    # Only configured route IDs are logged. Untrusted destination strings are never recorded.
    route: str | None
    size: int
    decision: str


@dataclass(frozen=True)
class Policy:
    mode: Mode = Mode.LOCAL
    audit: Callable[[Transfer], None] | None = None

    credentials: Callable[[], tuple[str, ...]] = field(default=tuple, repr=False, compare=False)

    def _values(self):
        values = self.credentials()
        if not isinstance(values, tuple) or any(not isinstance(s, str) or not s for s in values):
            raise PermissionError("invalid credential inventory")
        return sorted(set(values), key=len, reverse=True)

    def redact(self, text: str):
        """Remove known literals before JSON serialization, including quotes and Unicode."""
        for value in self._values():
            text = text.replace(value, "[REDACTED]")
        return text

    def _unsafe(self, payload: bytes):
        if CREDENTIAL.search(payload.replace(b'\\"', b'"')):
            return True
        for value in self._values():
            if value.encode() in payload or json.dumps(value)[1:-1].encode() in payload:
                return True
        return False

    def send(
        self,
        routes: dict[str, Route],
        destination: str,
        level: Level | None,
        payload: bytes,
        *,
        approved: bool = False,
        contains_secret: bool = False,
        before_encoding: bytes = b"",
    ):
        route = routes.get(destination)

        def record(decision):
            if self.audit:
                self.audit(
                    Transfer(
                        self.mode.value if isinstance(self.mode, Mode) else "unknown",
                        level.value if isinstance(level, Level) else "unknown",
                        "unknown"
                        if not route
                        else "telemetry"
                        if route.telemetry
                        else "inference"
                        if route.inference
                        else "tool",
                        destination
                        if route
                        and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", destination)
                        and self.redact(destination) == destination
                        else None,
                        len(payload) if isinstance(payload, bytes) else 0,
                        decision,
                    )
                )

        if (
            not isinstance(self.mode, Mode)
            or self.mode == Mode.OFFLINE
            or not route
            or route.telemetry is not False
            or type(route.inference) is not bool
            or not isinstance(level, Level)
            or level not in route.levels
            or (route.inference and self.mode != Mode.HYBRID)
            or (level != Level.PUBLIC and approved is not True)
            or contains_secret is not False
            or not isinstance(payload, bytes)
            or len(payload) > 65536
            or not isinstance(before_encoding, bytes)
            or len(before_encoding) > 65536
            or self._unsafe(payload)
            or (before_encoding and self._unsafe(before_encoding))
        ):
            record("denied")
            raise PermissionError("outbound transfer denied")
        record("authorized")
        try:
            route.deliver(payload)
        except Exception:
            record("transport-error")
            raise
        record("delivered")
