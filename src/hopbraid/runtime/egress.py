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


@dataclass(frozen=True)
class Policy:
    mode: Mode = Mode.LOCAL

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
        if (
            not isinstance(self.mode, Mode)
            or self.mode == Mode.OFFLINE
            or not route
            or not isinstance(level, Level)
            or level not in route.levels
            or (route.inference and self.mode != Mode.HYBRID)
            or (level != Level.PUBLIC and approved is not True)
            or contains_secret is not False
            or not isinstance(payload, bytes)
            or len(payload) > 65536
        ):
            raise PermissionError("outbound transfer denied")
        route.deliver(payload)
