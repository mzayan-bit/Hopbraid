"""A local read boundary. The host supplies grants, never a model or a server."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from hopbraid.contracts.capability import Capability

from .schema import Signature


@dataclass(frozen=True)
class ReadTool:
    signature: Signature
    invoke: Callable[[dict], Awaitable[dict]]


class Registry:
    def __init__(self, workspace: str):
        self.workspace = workspace
        self._tools: dict[str, ReadTool] = {}

    def register(self, tool: ReadTool) -> Capability:
        cap = tool.signature.capability
        if cap.workspace != self.workspace or cap.effect != "read" or not cap.permissions:
            raise ValueError("expected scoped read operation")
        if cap.capability_id in self._tools:
            raise ValueError("duplicate capability")
        self._tools[cap.capability_id] = tool
        return cap

    def discover(self, grants: frozenset[str]) -> tuple[Capability, ...]:
        return tuple(
            tool.signature.capability
            for _, tool in sorted(self._tools.items())
            if grants.issuperset(tool.signature.capability.permissions)
        )

    async def call(
        self,
        capability_id: str,
        revision: str,
        arguments: dict,
        *,
        grants: frozenset[str],
        budget=None,
    ) -> dict:
        tool = self._tools.get(capability_id)
        if tool is None or not grants.issuperset(tool.signature.capability.permissions):
            raise PermissionError("read unavailable")
        sig = tool.signature
        if sig.capability.revision != revision:
            raise ValueError("stale capability revision")
        sig.inputs.check(arguments)
        if budget is not None and not budget.claim(self.workspace):
            raise RuntimeError("call budget exhausted")
        result = await tool.invoke(dict(arguments))
        if sig.outputs is not None:
            sig.outputs.check(result)
        elif not isinstance(result, dict):
            raise ValueError("expected structured response")
        return result
