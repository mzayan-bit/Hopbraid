"""Compare one canonical plan via the library, CLI, loopback REST and MCP stdio."""

import asyncio
import http.client
import subprocess
import sys
from http.server import HTTPServer
from pathlib import Path
from threading import Thread

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from checks.studio_server import Handler
from hopbraid.sdk import LOCAL, PlanRequest, compile_plan


def rest(raw):
    with HTTPServer(("127.0.0.1", 0), Handler) as service:
        worker = Thread(target=service.serve_forever, daemon=True)
        worker.start()
        conn = http.client.HTTPConnection("127.0.0.1", service.server_port, timeout=5)
        try:
            for headers, status in [({}, 403), ({"X-Hopbraid": "studio"}, 200)]:
                conn.request("POST", "/api/v1/plan", raw, headers)
                response = conn.getresponse()
                data = response.read()
                if response.status != status:
                    raise RuntimeError("unexpected status")
            return data.decode()
        finally:
            conn.close()
            service.shutdown()
            worker.join()


async def main():
    path = Path(__file__).resolve().parents[1] / "examples/lookup.json"
    raw = path.read_bytes()
    expected = compile_plan(PlanRequest.model_validate_json(raw), LOCAL)
    cli = (
        await asyncio.to_thread(
            subprocess.check_output,
            [
                sys.executable,
                "-I",
                "-c",
                "from hopbraid.cli import main; main()",
                "plan",
                str(path),
            ],
            text=True,
            timeout=10,
        )
    ).strip()
    api = await asyncio.to_thread(rest, raw)
    config = StdioServerParameters(command=sys.executable, args=["-I", "-m", "hopbraid.mcp_server"])
    async with (
        asyncio.timeout(20),
        stdio_client(config) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()
        result = await session.call_tool("plan", {"request_json": raw.decode()})
        if result.isError or len(result.content) != 1:
            raise RuntimeError("MCP planning failed")
        mcp = result.content[0].text
    if not expected.canonical() == cli == api == mcp:
        raise RuntimeError("interface drift")
    print("Four matching plans", expected.plan.plan_id)


if __name__ == "__main__":
    asyncio.run(main())
