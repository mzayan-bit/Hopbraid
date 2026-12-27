"""Synthetic contract integration. This is a scripted control, not a planner trial."""

import asyncio
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel

from hopbraid.adapters.mcp import mcp_read
from hopbraid.adapters.openapi import local_get
from hopbraid.adapters.python import python_read
from hopbraid.adapters.registry import Registry
from hopbraid.runtime.egress import Level, Policy
from research.outcomes import score

WORLD = json.loads(
    Path(__file__).with_name("fixtures").joinpath("issue-collision.json").read_text()
)
SERVER = FastMCP("fixture")
PATH = "/projects/{project}/issues/{iid}"


class Deployment(BaseModel):
    project: int
    issue_global_id: int
    revision: str


@SERVER.tool()
def deployment() -> Deployment:
    """Read the selected deployment metadata."""
    return Deployment(**WORLD["deployment"])


def local_number(project: int, global_id: int) -> dict:
    """Resolve a global issue reference in a project."""
    row = next(i for i in WORLD["issues"] if (i["project"], i["id"]) == (project, global_id))
    return {"iid": row["iid"]}


class Issues(BaseHTTPRequestHandler):
    def do_GET(self):
        for row in WORLD["issues"]:
            if self.path == PATH.format_map(row):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(row).encode())
                return
        self.send_error(404)


def document(port: int) -> dict:
    params = [
        {"name": key, "in": "path", "required": True, "schema": {"type": "integer"}}
        for key in ("project", "iid")
    ]
    properties = {
        k: {"type": "integer" if k in ("project", "id", "iid") else "string"}
        for k in ("project", "id", "iid", "revision", "title")
    }
    schema = {"type": "object", "properties": properties, "required": list(properties)}
    op = {
        "operationId": "get_issue",
        "parameters": params,
        "responses": {
            "200": {"description": "Issue", "content": {"application/json": {"schema": schema}}}
        },
    }
    return {
        "openapi": "3.1.0",
        "info": {"title": "Issues", "version": "1"},
        "servers": [{"url": f"http://127.0.0.1:{port}"}],
        "paths": {PATH: {"get": op}},
    }


async def exercise(port: int, client: ClientSession) -> None:
    registry = Registry("lab")
    config = {"workspace": "lab", "provider": "fixture", "permission": "fixture.read"}
    read = registry.register(await mcp_read(client, operation="deployment", **config))
    resolve = registry.register(python_read(local_number, version="1", **config))
    issue = registry.register(
        local_get(
            document(port), port=port, path=PATH, policy=Policy(), level=Level.PUBLIC, **config
        )
    )
    if resolve.outputs is not None:
        raise AssertionError("missing output declaration was fabricated")

    async def call(cap, **args):
        return await registry.call(
            cap.capability_id, cap.revision, args, grants=frozenset({"fixture.read"})
        )

    data = await call(read)
    project = data["project"]
    number = await call(resolve, project=project, global_id=data["issue_global_id"])
    mapped = await call(issue, project=project, iid=number["iid"])
    copied = await call(issue, project=project, iid=data["issue_global_id"])
    alternative = next(row for row in WORLD["issues"] if row["revision"] == data["revision"])
    for path, row, expected in (
        ("mapped", mapped, True),
        ("copied", copied, False),
        ("revision", alternative, True),
    ):
        outcome = score(WORLD, {path: row}, citation=path, reported=row)
        if outcome.supported != expected:
            raise AssertionError(path)
        print(path, outcome)


async def check(port: int) -> None:
    config = StdioServerParameters(
        command=sys.executable, args=["-m", "research.local_route", "serve"]
    )
    async with (
        asyncio.timeout(20),
        stdio_client(config) as (reader, writer),
        ClientSession(reader, writer) as client,
    ):
        await client.initialize()
        await exercise(port, client)


if __name__ == "__main__":
    if sys.argv[1:] == ["serve"]:
        SERVER.run(transport="stdio")
    else:
        with HTTPServer(("127.0.0.1", 0), Issues) as http:
            thread = Thread(target=http.serve_forever)
            thread.start()
            try:
                asyncio.run(check(http.server_port))
            finally:
                http.shutdown()
                thread.join()
