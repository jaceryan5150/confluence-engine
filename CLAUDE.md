# Confluence Engine

## What This Is
Multi-method price level aggregation system for futures trading.
Computes levels from multiple technical methods, clusters them into zones,
scores by confluence density. Open-core, MIT licensed.

## Tech Stack
- Python 3.12, managed by uv
- DuckDB for local analytical storage
- FastAPI for REST API
- React + Vite + lightweight-charts for dashboard

## Commands
- `uv sync` — install dependencies
- `uv run pytest` — run tests
- `uv run pytest tests/test_methods/ -v` — run method tests
- `uv run uvicorn confluence_engine.api.app:create_app --factory --port 8000` — start API
- `cd frontend && npm run dev` — start frontend dev server
- `uv run ruff check src/` — lint
- `uv run ruff format src/` — format

## Architecture
- `src/confluence_engine/models.py` — Pydantic data models (Level, Zone, ScoredZone)
- `src/confluence_engine/methods/` — Each method implements compute_levels() -> list[Level]
- `src/confluence_engine/engine/` — Pipeline: fetch -> compute -> cluster -> score
- `src/confluence_engine/api/` — FastAPI REST endpoints
- `config/` — YAML method configs + JSON live weights

## Conventions
- Method classes implement the Method protocol from `methods/base.py`
- All methods return list[Level] with complete metadata
- Tests use fixture OHLCV data, not live API calls
- Config-driven: add methods by creating class + adding to methods.yaml
