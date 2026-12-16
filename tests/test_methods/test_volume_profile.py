import numpy as np
import pandas as pd
import pytest

from confluence_engine.methods.volume_profile import VolumeProfile


@pytest.fixture
def intraday_ohlcv_for_vp() -> pd.DataFrame:
    """Synthetic intraday bars for volume profile computation."""
    np.random.seed(123)
    n = 78
    base = 6830.0
    prices = base + np.cumsum(np.random.randn(n) * 2)
    volumes = np.random.randint(500, 5000, n)
    return pd.DataFrame({
        "open": prices,
        "high": prices + np.abs(np.random.randn(n) * 3),
        "low": prices - np.abs(np.random.randn(n) * 3),
        "close": prices + np.random.randn(n) * 1,
        "volume": volumes,
    }, index=pd.date_range("2026-03-07 09:30", periods=n, freq="5min"))


class TestVolumeProfile:
    def setup_method(self):
        self.method = VolumeProfile(config={
            "base_weight": 1.3,
            "family": "volume",
            "timeframes": ["intraday", "daily"],
            "lookback": 30,
            "value_area_pct": 0.7,
        })

    def test_produces_3_levels_from_intraday(self, intraday_ohlcv_for_vp):
        ohlcv = {"intraday": intraday_ohlcv_for_vp}
        levels = self.method.compute_levels(ohlcv)
        assert len(levels) == 3  # POC, VAH, VAL

    def test_poc_label(self, intraday_ohlcv_for_vp):
        ohlcv = {"intraday": intraday_ohlcv_for_vp}
        levels = self.method.compute_levels(ohlcv)
        poc = next(l for l in levels if l.label == "POC")
        assert poc.direction == "neutral"

    def test_vah_above_val(self, intraday_ohlcv_for_vp):
        ohlcv = {"intraday": intraday_ohlcv_for_vp}
        levels = self.method.compute_levels(ohlcv)
        vah = next(l for l in levels if l.label == "VAH")
        val = next(l for l in levels if l.label == "VAL")
        assert vah.price > val.price
        assert vah.direction == "resistance"
        assert val.direction == "support"

    def test_falls_back_to_daily(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        assert len(levels) == 3
        assert all(l.timeframe == "daily" for l in levels)

    def test_weight_from_config(self, intraday_ohlcv_for_vp):
        ohlcv = {"intraday": intraday_ohlcv_for_vp}
        levels = self.method.compute_levels(ohlcv)
        assert all(l.base_weight == 1.3 for l in levels)

    def test_insufficient_data_returns_empty(self):
        short = pd.DataFrame({
            "open": [100.0] * 3, "high": [105.0] * 3,
            "low": [95.0] * 3, "close": [102.0] * 3,
            "volume": [1000] * 3,
        }, index=pd.date_range("2026-01-01", periods=3, freq="B"))
        levels = self.method.compute_levels({"daily": short})
        assert len(levels) == 0
