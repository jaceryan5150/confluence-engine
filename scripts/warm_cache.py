"""Pre-fetch OHLCV data for all configured symbols to warm the DuckDB cache.

Run this once before starting the API so the dashboard loads instantly.

    uv run python scripts/warm_cache.py
"""
from __future__ import annotations

import os
import sys
import time

import yaml
from dotenv import load_dotenv

load_dotenv()

from confluence_engine.data.cache import DuckDBCache
from confluence_engine.data.fetcher import DataFetcher


def main():
    db_path = os.getenv("DUCKDB_PATH", "data/confluence.duckdb")
    db_dir = os.path.dirname(db_path)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    with open("config/methods.yaml") as f:
        config = yaml.safe_load(f) or {}

    data_sources = config.get("data_sources", {})
    timeframes = list(data_sources.keys()) or ["daily", "weekly", "monthly"]

    with open("config/symbols.yaml") as f:
        sym_config = yaml.safe_load(f)

    symbols = [s["symbol"] for s in sym_config.get("symbols", [])]

    if not symbols:
        print("No symbols configured in config/symbols.yaml")
        sys.exit(1)

    print(f"Warming cache for {len(symbols)} symbols across {len(timeframes)} timeframes")
    print(f"  Symbols:    {', '.join(symbols)}")
    print(f"  Timeframes: {', '.join(timeframes)}")
    print(f"  Database:   {db_path}")
    print()

    with DuckDBCache(db_path) as cache:
        fetcher = DataFetcher(cache, data_sources=data_sources)

        for symbol in symbols:
            print(f"  {symbol}...", end="", flush=True)
            start = time.time()
            result = fetcher.fetch(symbol, timeframes, force=True)
            elapsed = time.time() - start
            tfs = ", ".join(f"{tf} ({len(df)} bars)" for tf, df in result.items())
            print(f" done in {elapsed:.1f}s — {tfs}")

    print("\nCache warmed. Ready to start the API.")


if __name__ == "__main__":
    main()
