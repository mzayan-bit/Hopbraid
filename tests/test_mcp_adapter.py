import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from hopbraid.adapters.mcp import mcp_read

ARGS = {"workspace": "lab", "provider": "demo", "operation": "read", "permission": "read"}


def test_paginated_missing_schema():
    tool = SimpleNamespace(
        name="read", description=None, inputSchema={"type": "object"}, outputSchema=None
    )
    session = AsyncMock()
    session.list_tools.side_effect = [
        SimpleNamespace(tools=[], nextCursor="next"),
        SimpleNamespace(tools=[tool], nextCursor=None),
    ]
    assert asyncio.run(mcp_read(session, **ARGS)).signature.outputs is None
    session.call_tool.assert_not_called()


def test_pagination_loop():
    session = AsyncMock()
    session.list_tools.return_value = SimpleNamespace(tools=[], nextCursor="next")
    with pytest.raises(ValueError, match="loop"):
        asyncio.run(mcp_read(session, **ARGS))
