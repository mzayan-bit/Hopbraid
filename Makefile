.PHONY: check
check:
	uv sync --locked
	.venv/bin/ruff check .
	.venv/bin/ruff format --check .
	.venv/bin/python -I -m pytest -q
