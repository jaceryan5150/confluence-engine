from __future__ import annotations

import threading
from datetime import date

import duckdb
import pandas as pd


class DuckDBCache:
    """Write-through DuckDB cache for OHLCV data."""

    def __init__(self, db_path: str = "data/confluence.duckdb"):
        self.db_path = db_path
        self._conn = duckdb.connect(db_path)
        self._lock = threading.Lock()
        self._init_tables()

    def _init_tables(self):
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS ohlcv (
                symbol    VARCHAR,
                timeframe VARCHAR,
                ts        TIMESTAMP,
                open      DOUBLE,
                high      DOUBLE,
                low       DOUBLE,
                close     DOUBLE,
                volume    BIGINT,
                PRIMARY KEY (symbol, timeframe, ts)
            )
        """)

    def write(self, symbol: str, timeframe: str, df: pd.DataFrame) -> None:
        if df.empty:
            return
        records = df.copy()
        records["symbol"] = symbol
        records["timeframe"] = timeframe
        records["ts"] = records.index

        with self._lock:
            self._conn.execute(
                "DELETE FROM ohlcv WHERE symbol = ? AND timeframe = ? AND ts IN "
                "(SELECT ts FROM records)",
                [symbol, timeframe],
            )
            self._conn.execute(
                "INSERT INTO ohlcv SELECT symbol, timeframe, ts, open, high, low, close, volume "
                "FROM records"
            )

    def read(self, symbol: str, timeframe: str,
             limit: int | None = None) -> pd.DataFrame | None:
        query = "SELECT ts, open, high, low, close, volume FROM ohlcv "
        query += "WHERE symbol = ? AND timeframe = ? ORDER BY ts"
        if limit:
            query += f" LIMIT {limit}"

        with self._lock:
            result = self._conn.execute(query, [symbol, timeframe]).fetchdf()
        if result.empty:
            return None

        result = result.set_index("ts")
        result.index = pd.DatetimeIndex(result.index)
        return result

    def is_fresh(self, symbol: str, timeframe: str,
                 ttl_minutes: int | None = None) -> bool:
        """Check if cached data is fresh.

        Args:
            ttl_minutes: If set, data is fresh if newest bar is within this
                many minutes of now. If None, uses end-of-day logic (fresh if
                newest bar is from today).

        Note: DuckDB stores timestamps as naive local time, so all comparisons
        use naive local time to stay consistent.
        """
        with self._lock:
            result = self._conn.execute(
                "SELECT MAX(ts) as latest FROM ohlcv WHERE symbol = ? AND timeframe = ?",
                [symbol, timeframe],
            ).fetchone()
        if result is None or result[0] is None:
            return False

        latest = pd.Timestamp(result[0])

        if ttl_minutes is not None:
            now = pd.Timestamp.now()
            if latest.tzinfo is not None:
                latest = latest.tz_localize(None)
            age = now - latest
            return age.total_seconds() < ttl_minutes * 60

        return latest.date() >= date.today()

    def data_age_seconds(self, symbol: str, timeframe: str) -> float | None:
        """Return age of newest cached bar in seconds, or None if no data."""
        with self._lock:
            result = self._conn.execute(
                "SELECT MAX(ts) as latest FROM ohlcv WHERE symbol = ? AND timeframe = ?",
                [symbol, timeframe],
            ).fetchone()
        if result is None or result[0] is None:
            return None

        latest = pd.Timestamp(result[0])
        now = pd.Timestamp.now()
        if latest.tzinfo is not None:
            latest = latest.tz_localize(None)
        return (now - latest).total_seconds()

    def close(self):
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
