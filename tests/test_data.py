import pytest
import pandas as pd
from confluence_engine.data.cache import DuckDBCache


class TestDuckDBCache:
    def test_write_and_read(self, tmp_path):
        db_path = str(tmp_path / "test.duckdb")
        cache = DuckDBCache(db_path)

        df = pd.DataFrame({
            "open": [6800.0], "high": [6850.0], "low": [6790.0],
            "close": [6820.0], "volume": [100000],
        }, index=pd.DatetimeIndex([pd.Timestamp("2026-03-07")]))

        cache.write("ES=F", "daily", df)
        result = cache.read("ES=F", "daily")

        assert result is not None
        assert len(result) == 1
        assert result.iloc[0]["close"] == 6820.0

    def test_read_nonexistent_returns_none(self, tmp_path):
        db_path = str(tmp_path / "test.duckdb")
        cache = DuckDBCache(db_path)
        result = cache.read("ES=F", "daily")
        assert result is None

    def test_upsert_does_not_duplicate(self, tmp_path):
        db_path = str(tmp_path / "test.duckdb")
        cache = DuckDBCache(db_path)

        df = pd.DataFrame({
            "open": [6800.0], "high": [6850.0], "low": [6790.0],
            "close": [6820.0], "volume": [100000],
        }, index=pd.DatetimeIndex([pd.Timestamp("2026-03-07")]))

        cache.write("ES=F", "daily", df)
        cache.write("ES=F", "daily", df)  # Write again
        result = cache.read("ES=F", "daily")
        assert len(result) == 1

    def test_is_fresh_today(self, tmp_path):
        db_path = str(tmp_path / "test.duckdb")
        cache = DuckDBCache(db_path)

        df = pd.DataFrame({
            "open": [6800.0], "high": [6850.0], "low": [6790.0],
            "close": [6820.0], "volume": [100000],
        }, index=pd.DatetimeIndex([pd.Timestamp.now().normalize()]))

        cache.write("ES=F", "daily", df)
        assert cache.is_fresh("ES=F", "daily") is True

    def test_is_fresh_stale(self, tmp_path):
        db_path = str(tmp_path / "test.duckdb")
        cache = DuckDBCache(db_path)
        assert cache.is_fresh("ES=F", "daily") is False
