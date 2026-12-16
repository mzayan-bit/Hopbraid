"""Exercise the optional MCP extra over an actual child process, without external services."""

import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.fastmcp import FastMCP

from hopbraid.adapters.mcp import mcp_read
from hopbraid.adapters.registry import Registry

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
        registry = Registry("lab")
        cap = registry.register(
            await mcp_read(
                client, workspace="lab", provider="fixture", operation="identity", permission="read"
            )
        )
        result = await registry.call(
            cap.capability_id, cap.revision, {"record": 42}, grants=frozenset({"read"})
        )
        if result != {"result": 42}:
            raise RuntimeError("unexpected response")
        print("Local MCP verified", info.protocolVersion)


if __name__ == "__main__":
    if sys.argv[1:] == ["serve"]:
        server.run(transport="stdio")
    else:
        asyncio.run(check())
