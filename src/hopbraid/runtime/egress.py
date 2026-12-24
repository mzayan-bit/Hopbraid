"""Host-owned allowlist for classified transfers to configured transports."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum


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

    def send(
        self,
        routes: dict[str, Route],
        destination: str,
        level: Level | None,
        payload: bytes,
        *,
        approved: bool = False,
        contains_secret: bool = False,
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
                        destination if route else None,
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
