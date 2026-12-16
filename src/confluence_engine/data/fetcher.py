from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import yaml
import yfinance as yf

from confluence_engine.data.cache import DuckDBCache

logger = logging.getLogger(__name__)


class DataFetcher:
    """Multi-provider OHLCV fetcher with priority: Polygon > Alpaca > yfinance.
    Supports synthetic composite tickers from config/synthetics.yaml.
    Write-through caches to DuckDB."""

    def __init__(self, cache: DuckDBCache,
                 data_sources: dict[str, dict] | None = None,
                 config_dir: str = "config"):
        self.cache = cache
        self.data_sources = data_sources or {}
        self.synthetics = self._load_synthetics(config_dir)
        self._polygon_key = os.getenv("POLYGON_API_KEY")
        self._alpaca_key = os.getenv("ALPACA_API_KEY")
        self._alpaca_secret = os.getenv("ALPACA_SECRET_KEY")

        # Log active providers on init
        providers = ["yfinance (fallback)"]
        if self._polygon_key:
            providers.insert(0, "Polygon.io")
        if self._alpaca_key and self._alpaca_secret:
            providers.insert(-1, "Alpaca")
        logger.info("Data providers: %s", " > ".join(providers))

    def _load_synthetics(self, config_dir: str) -> dict:
        path = Path(config_dir) / "synthetics.yaml"
        if not path.exists():
            return {}
        with open(path) as f:
            return yaml.safe_load(f) or {}

    def _source_config(self, timeframe: str) -> dict:
        return self.data_sources.get(timeframe, {})

    def _ttl_minutes(self, timeframe: str) -> int | None:
        cfg = self._source_config(timeframe)
        return cfg.get("cache_ttl_minutes")

    def fetch(self, symbol: str, timeframes: list[str],
              force: bool = False) -> dict[str, pd.DataFrame]:
        result = {}
        for tf in timeframes:
            ttl = self._ttl_minutes(tf)
            if not force and self.cache.is_fresh(symbol, tf, ttl_minutes=ttl):
                cached = self.cache.read(symbol, tf)
                if cached is not None:
                    result[tf] = cached
                    continue

            try:
                if symbol in self.synthetics:
                    df = self._fetch_synthetic(symbol, tf)
                elif tf == "intraday" and self._polygon_key:
                    df = self._fetch_polygon(symbol, tf)
                elif tf == "intraday":
                    df = self._fetch_intraday(symbol)
                else:
                    df = self._fetch_yfinance(symbol, tf)
            except Exception as e:
                logger.warning("Fetch failed for %s/%s: %s — serving stale cache", symbol, tf, e)
                cached = self.cache.read(symbol, tf)
                if cached is not None:
                    result[tf] = cached
                continue

            if df is not None and not df.empty:
                self.cache.write(symbol, tf, df)
                result[tf] = df
            else:
                # No fresh data — try stale cache
                cached = self.cache.read(symbol, tf)
                if cached is not None:
                    logger.info("No fresh data for %s/%s, using stale cache", symbol, tf)
                    result[tf] = cached

        return result

    def _fetch_synthetic(self, symbol: str, timeframe: str) -> pd.DataFrame | None:
        """Build a composite OHLCV series from weighted components."""
        config = self.synthetics[symbol]
        components = config["components"]

        interval_map = {"daily": "1d", "weekly": "1wk", "monthly": "1mo"}
        interval = interval_map.get(timeframe)
        if interval is None:
            return None

        period = "6mo" if timeframe == "daily" else "2y"
        tickers = list(components.keys())
        raw = yf.download(tickers, period=period, interval=interval,
                          group_by="ticker", threads=True)

        if raw.empty:
            return None

        composite = None
        for ticker, params in components.items():
            divisor = params["divisor"]
            weight = params["weight"]

            if len(tickers) == 1:
                df = raw
            else:
                df = raw[ticker] if ticker in raw.columns.get_level_values(0) else None

            if df is None or df.empty:
                continue

            df.columns = [c.lower() for c in df.columns]
            scaled = df[["open", "high", "low", "close", "volume"]].copy()
            for col in ["open", "high", "low", "close"]:
                scaled[col] = (scaled[col] / divisor) * weight
            scaled["volume"] = scaled["volume"] * weight

            if composite is None:
                composite = scaled
            else:
                composite = composite.add(scaled, fill_value=0)

        if composite is None:
            return None

        return composite.dropna()

    def _fetch_polygon(self, symbol: str, timeframe: str) -> pd.DataFrame | None:
        """Fetch OHLCV from Polygon.io. Best for intraday (5-min bars)."""
        from polygon import RESTClient

        client = RESTClient(self._polygon_key)

        # Map timeframes to Polygon multiplier/timespan
        tf_map = {
            "intraday": (5, "minute"),
            "daily": (1, "day"),
            "weekly": (1, "week"),
            "monthly": (1, "month"),
        }
        if timeframe not in tf_map:
            return None

        multiplier, timespan = tf_map[timeframe]

        # Lookback periods
        if timeframe == "intraday":
            from_date = (datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d")
        elif timeframe == "daily":
            from_date = (datetime.now() - timedelta(days=180)).strftime("%Y-%m-%d")
        else:
            from_date = (datetime.now() - timedelta(days=730)).strftime("%Y-%m-%d")
        to_date = datetime.now().strftime("%Y-%m-%d")

        # Polygon uses different ticker formats:
        # Stocks: TSLA, NVDA, AAPL
        # Futures: ES=F -> needs mapping to Polygon format
        polygon_ticker = self._to_polygon_ticker(symbol)

        try:
            aggs = list(client.list_aggs(
                ticker=polygon_ticker,
                multiplier=multiplier,
                timespan=timespan,
                from_=from_date,
                to=to_date,
                limit=50000,
            ))
        except Exception as e:
            if "429" in str(e):
                logger.info("Polygon rate limited for %s/%s — falling back to yfinance", symbol, timeframe)
            else:
                logger.warning("Polygon fetch failed for %s/%s: %s — falling back", symbol, timeframe, e)
            if timeframe == "intraday":
                return self._fetch_intraday(symbol)
            return self._fetch_yfinance(symbol, timeframe)

        if not aggs:
            return None

        rows = []
        for bar in aggs:
            rows.append({
                "open": bar.open,
                "high": bar.high,
                "low": bar.low,
                "close": bar.close,
                "volume": bar.volume or 0,
                "ts": pd.Timestamp(bar.timestamp, unit="ms"),
            })

        df = pd.DataFrame(rows).set_index("ts")
        df.index = pd.DatetimeIndex(df.index)
        return df

    @staticmethod
    def _to_polygon_ticker(symbol: str) -> str:
        """Convert Yahoo-style symbols to Polygon format.
        ES=F -> not directly supported, fall through to yfinance.
        Stocks/ETFs pass through as-is."""
        # Futures need special handling — Polygon uses e.g. "ES" for continuous
        # but requires options contract format for specific months.
        # For now, stocks/ETFs/indices pass through directly.
        if symbol.endswith("=F"):
            # Polygon doesn't have a clean futures continuous contract API
            # on the free tier. Return the base symbol and let it try.
            return symbol.replace("=F", "")
        return symbol

    def _fetch_yfinance(self, symbol: str, timeframe: str) -> pd.DataFrame | None:
        cfg = self._source_config(timeframe)
        interval = cfg.get("interval")
        period = cfg.get("lookback")

        # Fallback for unconfigured timeframes
        if interval is None:
            interval_map = {"daily": "1d", "weekly": "1wk", "monthly": "1mo"}
            interval = interval_map.get(timeframe)
        if period is None:
            period = "6mo" if timeframe == "daily" else "2y"

        if interval is None:
            return None

        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period, interval=interval)

        if df.empty:
            return None

        df.columns = [c.lower() for c in df.columns]
        return df[["open", "high", "low", "close", "volume"]]

    def _fetch_intraday(self, symbol: str) -> pd.DataFrame | None:
        """Fetch intraday bars. Uses Alpaca if keys available, else yfinance."""
        api_key = os.getenv("ALPACA_API_KEY")
        secret_key = os.getenv("ALPACA_SECRET_KEY")

        if api_key and secret_key:
            return self._fetch_alpaca_intraday(symbol, api_key, secret_key)

        # Fallback: yfinance with configured interval
        cfg = self._source_config("intraday")
        interval = cfg.get("interval", "1h")
        lookback = cfg.get("lookback", "5d")

        ticker = yf.Ticker(symbol)
        df = ticker.history(period=lookback, interval=interval)
        if df.empty:
            return None
        df.columns = [c.lower() for c in df.columns]
        return df[["open", "high", "low", "close", "volume"]]

    def _fetch_alpaca_intraday(self, symbol: str, api_key: str,
                                secret_key: str) -> pd.DataFrame | None:
        from alpaca.data.historical import StockHistoricalDataClient
        from alpaca.data.requests import StockBarsRequest
        from alpaca.data.timeframe import TimeFrame

        client = StockHistoricalDataClient(api_key, secret_key)

        # Map futures symbols for Alpaca
        alpaca_symbol = symbol.replace("=F", "")

        request = StockBarsRequest(
            symbol_or_symbols=alpaca_symbol,
            timeframe=TimeFrame.Minute,
            start=datetime.now() - timedelta(days=1),
        )

        bars = client.get_stock_bars(request)
        df = bars.df

        if df.empty:
            return None

        if isinstance(df.index, pd.MultiIndex):
            df = df.droplevel(0)

        df.columns = [c.lower() for c in df.columns]
        return df[["open", "high", "low", "close", "volume"]]
