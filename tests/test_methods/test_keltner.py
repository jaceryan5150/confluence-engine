import pandas as pd

from confluence_engine.methods.keltner import KeltnerChannels


class TestKeltnerChannels:
    def setup_method(self):
        self.method = KeltnerChannels(config={
            "base_weight": 1.0,
            "family": "envelope",
            "timeframes": ["daily"],
            "ema_period": 20,
            "atr_period": 10,
            "multiplier": 1.5,
        })

    def test_produces_3_levels(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]
        assert len(daily) == 3  # center, upper, lower

    def test_center_is_ema(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        center = next(l for l in levels if l.label == "KC Mid")
        df = extended_ohlcv_dict["daily"]
        expected_ema = float(df["close"].ewm(span=20, adjust=False).mean().iloc[-1])
        assert abs(center.price - expected_ema) < 0.01

    def test_upper_is_resistance_lower_is_support(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        upper = next(l for l in levels if l.label == "KC Upper")
        lower = next(l for l in levels if l.label == "KC Lower")
        assert upper.direction == "resistance"
        assert lower.direction == "support"

    def test_insufficient_data_returns_empty(self):
        short = pd.DataFrame({
            "open": [100.0] * 5, "high": [105.0] * 5,
            "low": [95.0] * 5, "close": [102.0] * 5,
            "volume": [1000] * 5,
        }, index=pd.date_range("2026-01-01", periods=5, freq="B"))
        levels = self.method.compute_levels({"daily": short})
        assert len(levels) == 0

    def test_weight_from_config(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        assert all(l.base_weight == 1.0 for l in levels)
