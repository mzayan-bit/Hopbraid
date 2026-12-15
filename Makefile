.PHONY: check
check:
	uv sync --locked
	.venv/bin/ruff check .
	.venv/bin/ruff format --check .
	.venv/bin/python -I -m pytest -q

.PHONY: check-mcp
check-mcp:
	uv run --locked --extra mcp python -I checks/mcp_handshake.py
