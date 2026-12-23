"""Optional stdio planning endpoint. No registry dispatch or credential access."""

from mcp.server.fastmcp import FastMCP

from .sdk import plan_json

server = FastMCP("hopbraid")


@server.tool()
def plan(request_json: str) -> str:
    """Compile demo.read metadata without dispatch. Input is a serialized PlanRequest."""
    try:
        return plan_json(request_json.encode())
    except (ValueError, PermissionError, RecursionError):
        raise ValueError("invalid planning request") from None


if __name__ == "__main__":
    server.run(transport="stdio")
