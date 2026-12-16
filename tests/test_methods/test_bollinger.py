import pandas as pd

from confluence_engine.methods.bollinger import BollingerBands


class TestBollingerBands:
    def setup_method(self):
        self.method = BollingerBands(config={
            "base_weight": 1.0,
            "family": "envelope",
            "timeframes": ["daily"],
            "period": 20,
            "std_dev": 2.0,
        })

    def test_produces_3_levels(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]
        assert len(daily) == 3  # middle, upper, lower

    def test_middle_is_sma(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        middle = next(l for l in levels if l.label == "BB Mid")
        df = extended_ohlcv_dict["daily"]
        expected_sma = float(df["close"].iloc[-20:].mean())
        assert abs(middle.price - expected_sma) < 0.01

    def test_bands_symmetric_around_middle(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        middle = next(l for l in levels if l.label == "BB Mid").price
        upper = next(l for l in levels if l.label == "BB Upper").price
        lower = next(l for l in levels if l.label == "BB Lower").price
        assert abs((upper - middle) - (middle - lower)) < 0.01

    def test_upper_is_resistance_lower_is_support(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        upper = next(l for l in levels if l.label == "BB Upper")
        lower = next(l for l in levels if l.label == "BB Lower")
        assert upper.direction == "resistance"
        assert lower.direction == "support"

    def test_multi_timeframe_skips_short_data(self, extended_ohlcv_dict):
        method = BollingerBands(config={
            "base_weight": 1.0,
            "family": "envelope",
            "timeframes": ["daily", "weekly"],
            "period": 20,
            "std_dev": 2.0,
        })
        levels = method.compute_levels(extended_ohlcv_dict)
        # 200 daily bars -> 3 daily levels; 2 weekly bars < 20 period -> skipped
        assert len(levels) == 3
        assert all(l.timeframe == "daily" for l in levels)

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
