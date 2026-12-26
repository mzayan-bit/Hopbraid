FROM ghcr.io/astral-sh/uv:0.11.17 AS uv
FROM python:3.11-slim AS core
WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock README.md ./
COPY src/ src/
RUN uv sync --locked --no-dev --no-editable --no-cache
COPY research/ research/
RUN .venv/bin/python -m research.explorer > retrieval.generated.json && \
    .venv/bin/python -I -m hopbraid.contracts.export > catalog.generated.json

RUN .venv/bin/python -m research.transfer.export pilot.zip

FROM node:24-slim AS ui
WORKDIR /app/workbench
COPY workbench/package*.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY workbench/ ./
COPY --from=core /app/research /app/research
COPY --from=core /app/*.generated.json ./src/
RUN npm run build

FROM core AS notices
COPY checks/notices.py checks/
RUN --mount=type=bind,from=ui,source=/app/workbench,target=/app/workbench .venv/bin/python -I checks/notices.py > notices.txt

FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY --from=core /app/.venv .venv/
COPY --from=ui /app/workbench/dist workbench/dist/
COPY --from=core /app/pilot.zip workbench/dist/hopbraid-pilot.zip
COPY --from=notices /app/notices.txt workbench/dist/notices.txt
COPY checks/studio_server.py checks/
RUN mkdir artifacts && chown 10001:10001 artifacts
USER 10001:10001
CMD [".venv/bin/python", "-m", "checks.studio_server", "--container"]
