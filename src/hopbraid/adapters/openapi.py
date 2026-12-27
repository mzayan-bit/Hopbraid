"""Explicitly configured loopback GET subset of OpenAPI 3.1 for controlled services."""

import asyncio
import http.client
import json
import re
from urllib.parse import urlencode

from hopbraid.runtime.egress import Level, Policy, Route

from .registry import ReadTool
from .schema import signature

LIMIT = 65536


def _get(port: int, target: str) -> dict:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        connection.request("GET", target, headers={"Accept": "application/json"})
        reply = connection.getresponse()
        if reply.status != 200 or reply.headers.get_content_type() != "application/json":
            raise ValueError("expected JSON response with status 200")
        data = reply.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError("response too large")
        return json.loads(data)
    finally:
        connection.close()


def local_get(
    spec: dict,
    *,
    workspace: str,
    provider: str,
    permission: str,
    port: int,
    path: str,
    policy: Policy,
    level: Level | None,
) -> ReadTool:
    """Bind one trusted read. The caller pins the port independently of the document."""
    if not spec["openapi"].startswith("3.1.") or not 1 <= port <= 65535:
        raise ValueError("expected OpenAPI 3.1 and a valid port")
    origin = f"http://127.0.0.1:{port}"
    if spec.get("servers") != [{"url": origin}] or spec.get("security"):
        raise ValueError("only the configured local server is allowed")
    if not re.fullmatch(
        r"/(?:[A-Za-z0-9_-]+|\{[A-Za-z0-9_]+\})(?:/(?:[A-Za-z0-9_-]+|\{[A-Za-z0-9_]+\}))*", path
    ):
        raise ValueError("unsupported path")
    item = spec["paths"][path]
    op = item["get"]
    if any(k in item for k in ("parameters", "servers", "$ref")) or any(
        k in op for k in ("servers", "security", "requestBody", "$ref")
    ):
        raise ValueError("unsupported override")
    fields = {}
    required = []
    segments = set()
    for param in op.get("parameters", []):
        name = param["name"]
        if name in fields or param["in"] not in ("query", "path"):
            raise ValueError("unsupported parameter")
        fields[name] = param["schema"]
        if param.get("required"):
            required.append(name)
        if param["in"] == "path":
            if name not in required or fields[name].get("type") != "integer":
                raise ValueError("expected required integer path parameter")
            segments.add(name)
    if set(re.findall(r"\{(\w+)\}", path)) != segments:
        raise ValueError("path parameter mismatch")
    output = op["responses"]["200"]["content"]["application/json"].get("schema")
    sig = signature(
        workspace=workspace,
        provider=provider,
        source="openapi",
        operation=op["operationId"],
        description=op.get("summary", op["operationId"]),
        inputs={"type": "object", "properties": fields, "required": required},
        outputs=output,
        permission=permission,
        contract={"origin": origin, "path": path, "get": op},
    )

    async def invoke(arguments: dict) -> dict:
        target = path.format_map({name: arguments[name] for name in segments})
        query = urlencode(
            {
                k: json.dumps(v) if not isinstance(v, str) else v
                for k, v in arguments.items()
                if k not in segments
            }
        )
        wire = (target + ("?" + query if query else "")).encode("ascii")
        original = json.dumps(arguments, ensure_ascii=False, allow_nan=False).encode()

        def request():
            result = []

            def deliver(raw):
                result.append(_get(port, raw.decode("ascii")))

            policy.send(
                {provider: Route(deliver, frozenset({Level.PUBLIC}))},
                provider,
                level,
                wire,
                before_encoding=original,
            )
            return result[0]

        return await asyncio.to_thread(request)

    return ReadTool(sig, invoke)
