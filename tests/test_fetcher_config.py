from unittest.mock import patch

import pandas as pd
import pytest

from confluence_engine.data.cache import DuckDBCache
from confluence_engine.data.fetcher import DataFetcher


@pytest.fixture
def data_sources():
    return {
        "intraday": {"interval": "5m", "lookback": "5d", "cache_ttl_minutes": 5},
        "daily": {"interval": "1d", "lookback": "6mo", "cache_ttl_minutes": None},
        "weekly": {"interval": "1wk", "lookback": "2y", "cache_ttl_minutes": None},
        "monthly": {"interval": "1mo", "lookback": "2y", "cache_ttl_minutes": None},
    }


@pytest.fixture
def mock_cache(tmp_path):
    return DuckDBCache(str(tmp_path / "test.duckdb"))


class TestFetcherConfig:
    def test_fetcher_reads_interval_from_config(self, mock_cache, data_sources):
        fetcher = DataFetcher(cache=mock_cache, data_sources=data_sources)
        cfg = fetcher._source_config("daily")
        assert cfg["interval"] == "1d"
        assert cfg["lookback"] == "6mo"

    def test_fetcher_intraday_uses_5m_interval(self, mock_cache, data_sources):
        fetcher = DataFetcher(cache=mock_cache, data_sources=data_sources)
        cfg = fetcher._source_config("intraday")
        assert cfg["interval"] == "5m"
        assert cfg["lookback"] == "5d"

    def test_ttl_minutes_returns_configured_value(self, mock_cache, data_sources):
        fetcher = DataFetcher(cache=mock_cache, data_sources=data_sources)
        assert fetcher._ttl_minutes("intraday") == 5
        assert fetcher._ttl_minutes("daily") is None

    def test_unconfigured_timeframe_returns_empty(self, mock_cache, data_sources):
        fetcher = DataFetcher(cache=mock_cache, data_sources=data_sources)
        assert fetcher._source_config("unknown") == {}
        assert fetcher._ttl_minutes("unknown") is None


class TestStaleFallback:
    def test_serves_stale_cache_on_fetch_failure(self, tmp_path, data_sources):
        cache = DuckDBCache(str(tmp_path / "test.duckdb"))

        # Pre-populate cache with stale data
        yesterday = pd.Timestamp.now().normalize() - pd.Timedelta(days=1)
        df = pd.DataFrame({
            "open": [100.0], "high": [105.0], "low": [99.0],
            "close": [104.0], "volume": [1000],
        }, index=pd.DatetimeIndex([yesterday]))
        cache.write("ES=F", "daily", df)

        fetcher = DataFetcher(cache=cache, data_sources=data_sources)

        with patch.object(fetcher, "_fetch_yfinance", side_effect=Exception("network down")):
            result = fetcher.fetch("ES=F", ["daily"], force=True)

        assert "daily" in result
        assert len(result["daily"]) == 1
        assert result["daily"].iloc[0]["close"] == 104.0

    def test_no_cache_no_result_on_failure(self, tmp_path, data_sources):
        cache = DuckDBCache(str(tmp_path / "test.duckdb"))
        fetcher = DataFetcher(cache=cache, data_sources=data_sources)

        with patch.object(fetcher, "_fetch_yfinance", side_effect=Exception("network down")):
            result = fetcher.fetch("ES=F", ["daily"], force=True)

        assert "daily" not in result

    def test_empty_fetch_falls_back_to_stale_cache(self, tmp_path, data_sources):
        cache = DuckDBCache(str(tmp_path / "test.duckdb"))

        yesterday = pd.Timestamp.now().normalize() - pd.Timedelta(days=1)
        df = pd.DataFrame({
            "open": [100.0], "high": [105.0], "low": [99.0],
            "close": [104.0], "volume": [1000],
        }, index=pd.DatetimeIndex([yesterday]))
        cache.write("ES=F", "daily", df)

        fetcher = DataFetcher(cache=cache, data_sources=data_sources)

        with patch.object(fetcher, "_fetch_yfinance", return_value=None):
            result = fetcher.fetch("ES=F", ["daily"], force=True)

        assert "daily" in result
