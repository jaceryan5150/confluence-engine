"""Live data integration tests — requires network access.

Run with: uv run pytest -m live -v
Excluded from default test run.
"""

import pytest

from confluence_engine.data.cache import DuckDBCache
from confluence_engine.data.fetcher import DataFetcher
from confluence_engine.engine.pipeline import Pipeline


@pytest.mark.live
class TestLiveData:
    def test_spy_produces_zones(self, tmp_path):
        """Pipeline produces valid zones for SPY with real market data."""
        cache = DuckDBCache(str(tmp_path / "test.duckdb"))
        fetcher = DataFetcher(cache=cache)
        pipeline = Pipeline(config_dir="config", fetcher=fetcher)

        zones = pipeline.compute_zones("SPY")

        assert len(zones) > 0, "Expected at least one zone for SPY"

        for sz in zones:
            assert sz.zone.center_price > 0
            assert sz.grade in ("A", "B", "C")
            assert sz.score > 0
            assert len(sz.zone.levels) > 0
            assert len(sz.zone.methods) > 0

            for level in sz.zone.levels:
                assert level.price > 0
                assert level.method != ""
                assert level.timeframe in ("daily", "weekly", "monthly", "intraday")

        cache.close()

    def test_spy_zones_sorted_by_score(self, tmp_path):
        """Zones come back sorted highest score first."""
        cache = DuckDBCache(str(tmp_path / "test.duckdb"))
        fetcher = DataFetcher(cache=cache)
        pipeline = Pipeline(config_dir="config", fetcher=fetcher)

        zones = pipeline.compute_zones("SPY")

        scores = [z.score for z in zones]
        assert scores == sorted(scores, reverse=True)

        cache.close()
