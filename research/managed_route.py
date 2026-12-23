"""Run the three real local transports using the shared metadata compiler."""

import asyncio
import sys
from http.server import HTTPServer
from threading import Thread

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from hopbraid.adapters.mcp import mcp_read
from hopbraid.adapters.openapi import local_get
from hopbraid.adapters.python import python_read
from hopbraid.adapters.registry import Registry
from hopbraid.managed import annotate, investigate
from hopbraid.sdk import Identity
from research.local_route import PATH, WORLD, Issues, document, local_number


async def exercise(client, port):
    registry = Registry("lab")
    config = {"workspace": "lab", "provider": "fixture", "permission": "fixture.read"}
    project = ("project", "id", "demo")
    ref = ("issue", "global", "demo")
    local = ("issue", "number", "demo")
    title = ("issue", "title", "demo")
    registry.register(
        annotate(
            await mcp_read(client, operation="deployment", **config),
            {("outputs", "project"): project, ("outputs", "issue_global_id"): ref},
        )
    )
    outputs = {"type": "object", "properties": {"iid": {"type": "integer"}}, "required": ["iid"]}
    registry.register(
        annotate(
            python_read(local_number, version="1", outputs=outputs, **config),
            {
                ("inputs", "project"): project,
                ("inputs", "global_id"): ref,
                ("outputs", "iid"): local,
            },
        )
    )
    issue = registry.register(
        annotate(
            local_get(document(port), port=port, path=PATH, **config),
            {("inputs", "project"): project, ("inputs", "iid"): local, ("outputs", "title"): title},
        )
    )
    identity = Identity("lab", "local", frozenset({"fixture.read"}))
    target = next(f for f in issue.outputs if f.path == "title")
    result = await investigate(
        registry, lambda: identity, "Find the deployment issue title", target
    )
    from hopbraid.runtime.journal import digest, encode

    expected = next(
        row for row in WORLD["issues"] if row["id"] == WORLD["deployment"]["issue_global_id"]
    )
    if len(result.evidence) != 3 or result.evidence[-1]["output_digest"] != digest(
        encode(expected)
    ):
        raise ValueError("wrong identity or route")
    print("Verified", result.plan_id, result.value, [r["capability"] for r in result.evidence])


async def main(port):
    config = StdioServerParameters(
        command=sys.executable, args=["-m", "research.local_route", "serve"]
    )
    async with (
        asyncio.timeout(20),
        stdio_client(config) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()
        await exercise(session, port)


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 0), Issues) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            asyncio.run(main(server.server_port))
        finally:
            server.shutdown()
            thread.join()
