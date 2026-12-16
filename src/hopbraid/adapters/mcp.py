"""Wrap an initialized MCP client session. Only host-designated reads are eligible."""

from typing import TYPE_CHECKING

from .registry import ReadTool
from .schema import signature

if TYPE_CHECKING:
    from mcp import ClientSession


async def mcp_read(
    session: "ClientSession", *, workspace: str, provider: str, operation: str, permission: str
) -> ReadTool:
    cursor = None
    seen = set()
    match = None
    for _ in range(100):
        page = await session.list_tools(cursor=cursor)
        for tool in page.tools:
            if tool.name == operation:
                if match is not None:
                    raise ValueError("duplicate MCP operation")
                match = tool
        cursor = page.nextCursor
        if cursor is None:
            break
        if cursor in seen:
            raise ValueError("MCP pagination loop")
        seen.add(cursor)
    else:
        raise ValueError("MCP discovery exceeded page limit")
    if match is None:
        raise LookupError("configured operation missing")
    sig = signature(
        workspace=workspace,
        provider=provider,
        operation=operation,
        permission=permission,
        description=match.description or operation,
        source="mcp",
        inputs=match.inputSchema,
        outputs=match.outputSchema,
        contract={"name": operation},
    )

    async def invoke(arguments: dict) -> dict:
        result = await session.call_tool(operation, arguments)
        if result.isError or result.structuredContent is None:
            raise ValueError("MCP operation failed or lacks structured result")
        return result.structuredContent

    return ReadTool(sig, invoke)
