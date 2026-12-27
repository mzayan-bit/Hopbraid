"""Run the three real local transports using the shared metadata compiler."""

import asyncio
import json
import sys
from dataclasses import asdict
from http.server import HTTPServer
from threading import Thread

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from hopbraid.adapters.mcp import mcp_read
from hopbraid.adapters.openapi import local_get
from hopbraid.adapters.python import python_read
from hopbraid.adapters.registry import Registry
from hopbraid.managed import annotate, investigate
from hopbraid.runtime.egress import Level, Policy
from hopbraid.sdk import Identity
from research.local_route import PATH, WORLD, Issues, document, local_number


def issue_by_reference(project: int, global_id: int) -> dict:
    """Read the issue by its project and global reference from a trusted mirror."""
    return next(
        row.copy() for row in WORLD["issues"] if (row["project"], row["id"]) == (project, global_id)
    )


async def exercise(client, port, *, mirror=False):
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
    if mirror:
        properties = {
            name: {"type": "integer" if name in ("project", "id", "iid") else "string"}
            for name in ("project", "id", "iid", "revision", "title")
        }
        schema = {"type": "object", "properties": properties, "required": list(properties)}
        issue = registry.register(
            annotate(
                python_read(issue_by_reference, version="1", outputs=schema, **config),
                {
                    ("inputs", "project"): project,
                    ("inputs", "global_id"): ref,
                    ("outputs", "title"): title,
                },
            )
        )
    else:
        outputs = {
            "type": "object",
            "properties": {"iid": {"type": "integer"}},
            "required": ["iid"],
        }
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
                local_get(
                    document(port),
                    port=port,
                    path=PATH,
                    policy=Policy(),
                    level=Level.PUBLIC,
                    **config,
                ),
                {
                    ("inputs", "project"): project,
                    ("inputs", "iid"): local,
                    ("outputs", "title"): title,
                },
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
    if (
        result.value != expected["title"]
        or len(result.evidence) != (2 if mirror else 3)
        or result.evidence[-1]["output_digest"] != digest(encode(expected))
    ):
        raise ValueError("wrong identity or route")
    return asdict(result) | {"citation": expected}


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
        primary = await exercise(session, port)
        alternate = await exercise(session, port, mirror=True)
        print(json.dumps({"synthetic": True, "primary": primary, "mirror": alternate}, indent=2))


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 0), Issues) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            asyncio.run(main(server.server_port))
        finally:
            server.shutdown()
            thread.join()
