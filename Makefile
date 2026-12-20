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
	uv run --locked python -m research.explorer > workbench/src/retrieval.generated.json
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

.PHONY: check-interrupt
check-interrupt:
	LANGSMITH_TRACING=false uv run --no-project --python 3.11 --with langgraph==1.3.3 --with langgraph-checkpoint-sqlite==3.2.0 checks/interrupt_comparison.py

.PHONY: studio
studio: workbench
	.venv/bin/python -I checks/studio_server.py

.PHONY: check-recovery
check-recovery:
	uv run --locked python -I checks/recover_effect.py
