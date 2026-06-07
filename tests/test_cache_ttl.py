import pandas as pd

from confluence_engine.data.cache import DuckDBCache


class TestCacheTTL:
    def _write_bars(self, cache, symbol, timeframe, timestamps):
        """Helper to write bars at specific timestamps."""
        df = pd.DataFrame({
            "open": [100.0] * len(timestamps),
            "high": [105.0] * len(timestamps),
            "low": [99.0] * len(timestamps),
            "close": [104.0] * len(timestamps),
            "volume": [1000] * len(timestamps),
        }, index=pd.DatetimeIndex(timestamps))
        cache.write(symbol, timeframe, df)

    def test_intraday_fresh_within_ttl(self, tmp_path):
        cache = DuckDBCache(str(tmp_path / "test.duckdb"))
        now = pd.Timestamp.now()
        self._write_bars(cache, "ES=F", "intraday", [now - pd.Timedelta(minutes=2)])
        assert cache.is_fresh("ES=F", "intraday", ttl_minutes=5) is True

    def test_intraday_stale_past_ttl(self, tmp_path):
        cache = DuckDBCache(str(tmp_path / "test.duckdb"))
        now = pd.Timestamp.now()
        self._write_bars(cache, "ES=F", "intraday", [now - pd.Timedelta(minutes=10)])
        assert cache.is_fresh("ES=F", "intraday", ttl_minutes=5) is False

    def test_daily_fresh_with_null_ttl(self, tmp_path):
        """Null TTL uses end-of-day logic: fresh if latest bar is from today."""
        cache = DuckDBCache(str(tmp_path / "test.duckdb"))
        today = pd.Timestamp.now().normalize()
        self._write_bars(cache, "ES=F", "daily", [today])
        assert cache.is_fresh("ES=F", "daily", ttl_minutes=None) is True

    def test_daily_stale_with_null_ttl(self, tmp_path):
        cache = DuckDBCache(str(tmp_path / "test.duckdb"))
        yesterday = pd.Timestamp.now().normalize() - pd.Timedelta(days=1)
        self._write_bars(cache, "ES=F", "daily", [yesterday])
        assert cache.is_fresh("ES=F", "daily", ttl_minutes=None) is False

    def test_no_data_is_never_fresh(self, tmp_path):
        cache = DuckDBCache(str(tmp_path / "test.duckdb"))
        assert cache.is_fresh("ES=F", "intraday", ttl_minutes=5) is False
        assert cache.is_fresh("ES=F", "daily", ttl_minutes=None) is False


class TestDataAge:
    def test_data_age_seconds(self, tmp_path):
        cache = DuckDBCache(str(tmp_path / "test.duckdb"))
        now = pd.Timestamp.now()
        ts = now - pd.Timedelta(seconds=30)
        df = pd.DataFrame({
            "open": [100.0], "high": [105.0], "low": [99.0],
            "close": [104.0], "volume": [1000],
        }, index=pd.DatetimeIndex([ts]))
        cache.write("ES=F", "intraday", df)

        age = cache.data_age_seconds("ES=F", "intraday")
        assert age is not None
        assert 25 < age < 60  # Allow some test execution time

    def test_data_age_no_data_returns_none(self, tmp_path):
        cache = DuckDBCache(str(tmp_path / "test.duckdb"))
        assert cache.data_age_seconds("ES=F", "intraday") is None
