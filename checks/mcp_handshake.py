"""Exercise the optional MCP extra over an actual child process, without external services."""

import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.fastmcp import FastMCP

server = FastMCP("hopbraid-local-check")


@server.tool()
def identity(record: int) -> int:
    """Return a synthetic record number without performing any I/O."""
    return record


async def check() -> None:
    config = StdioServerParameters(
        command=sys.executable, args=[str(Path(__file__).resolve()), "serve"]
    )
    async with (
        asyncio.timeout(20),
        stdio_client(config) as (reader, writer),
        ClientSession(reader, writer) as client,
    ):
        info = await client.initialize()
        tools = await client.list_tools()
        if [t.name for t in tools.tools] != ["identity"]:
            raise RuntimeError("unexpected tool list")
        result = await client.call_tool("identity", {"record": 42})
        if result.isError or result.structuredContent != {"result": 42}:
            raise RuntimeError("unexpected response")
        print("Local MCP verified", info.protocolVersion)


if __name__ == "__main__":
    if sys.argv[1:] == ["serve"]:
        server.run(transport="stdio")
    else:
        asyncio.run(check())
