"""Trusted, explicitly supplied Python functions with flat, named inputs."""

import inspect
from collections.abc import Callable

from .registry import ReadTool
from .schema import signature


def python_read(
    fn: Callable,
    *,
    workspace: str,
    provider: str,
    permission: str,
    version: str,
    outputs: dict | None = None,
) -> ReadTool:
    if not inspect.isfunction(fn) or not version:
        raise ValueError("pass a versioned Python function")
    parameters = inspect.signature(fn, eval_str=False).parameters
    properties = {}
    kinds = {str: "string", int: "integer", bool: "boolean", float: "number"}
    for name, p in parameters.items():
        if (
            p.kind not in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)
            or p.annotation not in kinds
            or p.default is not p.empty
        ):
            raise ValueError(
                "expected required named parameters with concrete primitive annotations"
            )
        properties[name] = {"type": kinds[p.annotation]}
    inputs = {"type": "object", "properties": properties, "required": list(parameters)}
    sig = signature(
        workspace=workspace,
        provider=provider,
        source="python",
        operation=fn.__name__,
        description=inspect.getdoc(fn) or fn.__name__,
        inputs=inputs,
        outputs=outputs,
        permission=permission,
        contract={"version": version},
    )

    async def invoke(arguments: dict) -> dict:
        result = fn(**arguments)
        if inspect.isawaitable(result):
            return await result
        return result

    return ReadTool(sig, invoke)
