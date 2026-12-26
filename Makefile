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
	uv run --locked python -m research.transfer.export workbench/dist/hopbraid-pilot.zip
	uv run --locked python -I checks/notices.py > workbench/dist/notices.txt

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

.PHONY: check-parity
check-parity:
	uv run --locked --extra mcp python -m checks.parity

.PHONY: check-managed
check-managed:
	uv run --locked --extra mcp python -m research.managed_route

.PHONY: check-frameworks
check-frameworks:
	OPENAI_AGENTS_DISABLE_TRACING=1 LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false uv run --no-project --python 3.11 --with-editable . --with langgraph==1.3.3 --with openai-agents==0.29.0 python -I examples/framework_planning.py

.PHONY: check-transfers
check-transfers:
	uv run --locked python -m checks.transfer_matrix

.PHONY: check-preview
# Run serially. uv sync and the Studio browser check each own shared local state.
check-preview:
	$(MAKE) -j1 check check-core workbench
	.venv/bin/python -m checks.verify_pilot
	.venv/bin/python -m checks.studio_scope
	$(MAKE) -j1 check-recovery check-transfers
	UV_PROJECT_ENVIRONMENT=.cache/parity $(MAKE) -j1 check-parity check-managed
	$(MAKE) -j1 check-frameworks
	cd workbench && node studio-check.mjs && node check.mjs
