from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

import yaml
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from confluence_engine.api.routes import create_router
from confluence_engine.engine.pipeline import Pipeline

logger = logging.getLogger(__name__)


def create_app(pipeline: Pipeline | None = None,
               symbols: list[dict] | None = None) -> FastAPI:

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        loop = asyncio.get_event_loop()

        async def _warm_cache():
            sym_list = [s["symbol"] for s in app.state.symbols]
            logger.info("Background cache warmup starting for %d symbols", len(sym_list))
            for sym in sym_list:
                try:
                    await loop.run_in_executor(
                        None, app.state.pipeline.compute_zones_with_age, sym
                    )
                    logger.info("Cache warm done: %s", sym)
                except Exception as exc:
                    logger.warning("Cache warm failed for %s: %s", sym, exc)
            logger.info("Background cache warmup complete")

        task = asyncio.create_task(_warm_cache())
        yield
        if not task.done():
            task.cancel()

    app = FastAPI(
        title="Confluence Engine",
        description="Multi-method price level aggregation API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if pipeline is None:
        import os

        from confluence_engine.data.cache import DuckDBCache
        from confluence_engine.data.fetcher import DataFetcher

        db_path = os.getenv("DUCKDB_PATH", "data/confluence.duckdb")
        db_dir = os.path.dirname(db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        cache = DuckDBCache(db_path)
        fetcher = DataFetcher(cache, config_dir="config")
        pipeline = Pipeline(config_dir="config", fetcher=fetcher)

    if symbols is None:
        try:
            with open("config/symbols.yaml") as f:
                sym_config = yaml.safe_load(f) or {}
            symbols = sym_config.get("symbols", [])
        except FileNotFoundError:
            symbols = []

    app.state.pipeline = pipeline
    app.state.symbols = symbols

    router = create_router()
    app.include_router(router, prefix="/api")

    # Serve built frontend in production
    static_dir = Path(__file__).resolve().parent.parent.parent.parent / "frontend" / "dist"
    if static_dir.exists():
        from fastapi.responses import FileResponse

        app.mount("/assets", StaticFiles(directory=str(static_dir / "assets")), name="static")

        @app.get("/{full_path:path}")
        async def serve_spa(full_path: str):
            return FileResponse(str(static_dir / "index.html"))

    return app
