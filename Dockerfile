FROM python:3.12-slim AS builder

WORKDIR /app

# Install Node for frontend build
RUN apt-get update && apt-get install -y --no-install-recommends nodejs npm && rm -rf /var/lib/apt/lists/*

# Install Python deps (README.md needed by hatchling)
COPY pyproject.toml uv.lock README.md ./
COPY src/ src/
RUN pip install uv && uv sync --no-dev

# Build frontend
COPY frontend/package.json frontend/package-lock.json frontend/
RUN cd frontend && npm ci

COPY frontend/ frontend/
RUN cd frontend && npx vite build

# Runtime
FROM python:3.12-slim

WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/frontend/dist /app/frontend/dist
COPY --from=builder /app/src /app/src
COPY config/ config/

ENV PATH="/app/.venv/bin:$PATH"
ENV DUCKDB_PATH=data/confluence.duckdb

RUN mkdir -p data

EXPOSE 8000

CMD uvicorn confluence_engine.api.app:create_app --factory --host 0.0.0.0 --port ${PORT:-8000}
