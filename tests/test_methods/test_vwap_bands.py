import numpy as np
import pandas as pd
import pytest

from confluence_engine.methods.vwap_bands import VWAPBands


@pytest.fixture
def intraday_ohlcv() -> pd.DataFrame:
    """Synthetic 5-min bars for VWAP computation."""
    np.random.seed(42)
    n = 78  # ~6.5 hour session at 5min bars
    base_price = 6830.0
    prices = base_price + np.cumsum(np.random.randn(n) * 2)
    volumes = np.random.randint(500, 5000, n)

    return pd.DataFrame({
        "open": prices,
        "high": prices + np.abs(np.random.randn(n) * 3),
        "low": prices - np.abs(np.random.randn(n) * 3),
        "close": prices + np.random.randn(n) * 1,
        "volume": volumes,
    }, index=pd.date_range("2026-03-07 09:30", periods=n, freq="5min"))


class TestVWAPBands:
    def setup_method(self):
        self.method = VWAPBands(config={
            "base_weight": 1.3,
            "family": "volume",
            "timeframes": ["intraday"],
            "std_devs": [1, 2, 3],
        })

    def test_produces_7_levels(self, intraday_ohlcv):
        ohlcv = {"intraday": intraday_ohlcv}
        levels = self.method.compute_levels(ohlcv)
        # VWAP, +1s, +2s, +3s, -1s, -2s, -3s = 7 levels
        assert len(levels) == 7

    def test_vwap_is_volume_weighted(self, intraday_ohlcv):
        ohlcv = {"intraday": intraday_ohlcv}
        levels = self.method.compute_levels(ohlcv)
        vwap_level = next(l for l in levels if l.label == "VWAP")

        # Manual VWAP calculation
        typical = (
            intraday_ohlcv["high"] + intraday_ohlcv["low"] + intraday_ohlcv["close"]
        ) / 3
        vwap = (typical * intraday_ohlcv["volume"]).sum() / intraday_ohlcv["volume"].sum()

        assert abs(vwap_level.price - vwap) < 0.01

    def test_bands_are_symmetric(self, intraday_ohlcv):
        ohlcv = {"intraday": intraday_ohlcv}
        levels = self.method.compute_levels(ohlcv)
        vwap = next(l for l in levels if l.label == "VWAP").price
        plus1 = next(l for l in levels if l.label == "VWAP+1σ").price
        minus1 = next(l for l in levels if l.label == "VWAP-1σ").price

        assert abs((plus1 - vwap) - (vwap - minus1)) < 0.01

    def test_upper_bands_are_resistance(self, intraday_ohlcv):
        ohlcv = {"intraday": intraday_ohlcv}
        levels = self.method.compute_levels(ohlcv)
        upper = [l for l in levels if "+" in l.label]
        assert all(l.direction == "resistance" for l in upper)

    def test_lower_bands_are_support(self, intraday_ohlcv):
        ohlcv = {"intraday": intraday_ohlcv}
        levels = self.method.compute_levels(ohlcv)
        lower = [l for l in levels if "-" in l.label]
        assert all(l.direction == "support" for l in lower)
