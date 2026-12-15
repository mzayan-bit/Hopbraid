# Hopbraid

**Discover. Compose. Execute.**

Retrieval-Augmented Capability Intelligence and Semantic Composition for Autonomous Agents

Hopbraid investigates a failure that survives schema validation. Two tools can accept integers called `id` while referring to entirely different records. What evidence should an agent require before it connects them?

This repository is in early development. There are no validated benchmark or production-readiness claims. The Python library lives under `src/hopbraid`. Research cases, optional integrations and the workbench stay outside the core dependency path.

## Local verification

Install uv and Python 3.11.15. From the repository root run `make check`. The first sync downloads locked dependencies. Tests require no model, API credentials or paid service.

For a library-only environment run `uv sync --locked --no-dev` and `.venv/bin/python -I -c "import hopbraid"`. Use `make check` again to restore development tools.

Keep local artifacts and credentials out of commits. Use only synthetic or explicitly authorized inputs when evaluating tools.
