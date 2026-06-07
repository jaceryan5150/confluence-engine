"""CLI: compute and display today's zones for configured symbols."""
from __future__ import annotations

from dotenv import load_dotenv

load_dotenv()

from confluence_engine.data.cache import DuckDBCache
from confluence_engine.data.fetcher import DataFetcher
from confluence_engine.engine.pipeline import Pipeline


def main():
    import os
    import yaml

    db_path = os.getenv("DUCKDB_PATH", "data/confluence.duckdb")
    db_dir = os.path.dirname(db_path)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    with DuckDBCache(db_path) as cache:
        fetcher = DataFetcher(cache)
        pipeline = Pipeline(config_dir="config", fetcher=fetcher)

        # Load symbols
        with open("config/symbols.yaml") as f:
            config = yaml.safe_load(f)

        symbols = [s["symbol"] for s in config.get("symbols", [])]

        for symbol in symbols:
            print(f"\n{'='*60}")
            print(f"  {symbol} — Confluence Zones")
            print(f"{'='*60}\n")

            zones = pipeline.compute_zones(symbol)

            if not zones:
                print("  No zones computed.\n")
                continue

            for z in zones:
                grade_color = {"A": "\033[32m", "B": "\033[33m", "C": "\033[90m"}
                reset = "\033[0m"
                color = grade_color.get(z.grade, "")

                print(f"  {color}[{z.grade}] {z.zone.center_price:>10.2f}  "
                      f"score={z.score:.1f}  methods={z.zone.method_count}  "
                      f"{', '.join(z.zone.methods)}{reset}")

                for level in z.zone.levels:
                    print(f"       {level.price:>10.2f}  {level.method:<18} "
                          f"{level.label:<8} {level.timeframe}")
                print()


if __name__ == "__main__":
    main()
