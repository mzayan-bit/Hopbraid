"""Freeze only authorized metadata for a single discovery context."""

from dataclasses import dataclass
from hashlib import sha256

from hopbraid.contracts.capability import Capability


@dataclass(frozen=True)
class Hit:
    key: str
    score: float


@dataclass(frozen=True)
class Snapshot:
    tools: tuple[Capability, ...]

    def __post_init__(self):
        if not isinstance(self.tools, tuple) or not 1 <= len(self.tools) <= 10000:
            raise ValueError("expected 1 to 10000 tools")
        if len({t.workspace for t in self.tools}) != 1 or len(
            {t.capability_id for t in self.tools}
        ) != len(self.tools):
            raise ValueError("mixed workspace or duplicate")
        if any(len(t.canonical().encode()) > 32768 for t in self.tools):
            raise ValueError("oversized record")
        object.__setattr__(self, "tools", tuple(sorted(self.tools, key=lambda t: t.capability_id)))

    @classmethod
    def authorized(cls, tools, workspace: str, grants: frozenset[str]):
        return cls(
            tuple(
                t
                for t in tools
                if t.workspace == workspace and t.permissions and grants.issuperset(t.permissions)
            )
        )

    @property
    def digest(self):
        return sha256("".join(t.revision for t in self.tools).encode()).hexdigest()

    def documents(self):
        return {
            t.capability_id: " ".join(
                [
                    t.operation,
                    t.description,
                    *(
                        " ".join(x for x in (f.path, f.kind, f.entity, f.namespace, f.scope) if x)
                        for f in (*t.inputs, *(t.outputs or ()))
                    ),
                ]
            )
            for t in self.tools
        }


def validate_query(query: str):
    if not query.strip() or len(query.encode()) > 2048:
        raise ValueError("expected nonempty query up to 2048 bytes")
