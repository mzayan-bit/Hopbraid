.PHONY: check
check:
	uv sync --locked
	.venv/bin/ruff check .
	.venv/bin/ruff format --check .
	.venv/bin/python -I -m pytest -q

.PHONY: check-mcp
check-mcp:
	uv run --locked --extra mcp python -I checks/mcp_handshake.py

.PHONY: schemas workbench
schemas:
	uv run --locked python -I -m hopbraid.contracts.export > workbench/src/catalog.generated.json

workbench: schemas
	cd workbench && npm ci --ignore-scripts --no-audit --no-fund && npm run build

.PHONY: check-core
check-core:
	python3 checks/core_install.py

.PHONY: check-route
check-route:
	uv run --locked --extra mcp python -m research.local_route

.PHONY: check-boundary
check-boundary:
	uv run --locked python -I checks/network_boundary.py
