import pandas as pd

from confluence_engine.methods.atr_envelopes import ATREnvelopes


class TestATREnvelopes:
    def setup_method(self):
        self.method = ATREnvelopes(config={
            "base_weight": 0.9,
            "family": "envelope",
            "timeframes": ["daily"],
            "atr_period": 14,
            "multipliers": [1, 2],
        })

    def test_produces_5_levels(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]
        # center + (+1ATR, -1ATR, +2ATR, -2ATR) = 5
        assert len(daily) == 5

    def test_center_is_current_close(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        center = next(l for l in levels if l.label == "ATR Center")
        expected = float(extended_ohlcv_dict["daily"]["close"].iloc[-1])
        assert abs(center.price - expected) < 0.01

    def test_envelopes_symmetric(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        center = next(l for l in levels if l.label == "ATR Center").price
        plus1 = next(l for l in levels if l.label == "+1 ATR").price
        minus1 = next(l for l in levels if l.label == "-1 ATR").price
        assert abs((plus1 - center) - (center - minus1)) < 0.01

    def test_directions_correct(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        for l in levels:
            if "+" in l.label:
                assert l.direction == "resistance"
            elif "-" in l.label:
                assert l.direction == "support"
            else:
                assert l.direction == "neutral"

    def test_weight_from_config(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        assert all(l.base_weight == 0.9 for l in levels)

    def test_insufficient_data_returns_empty(self):
        short = pd.DataFrame({
            "open": [100.0] * 5, "high": [105.0] * 5,
            "low": [95.0] * 5, "close": [102.0] * 5,
            "volume": [1000] * 5,
        }, index=pd.date_range("2026-01-01", periods=5, freq="B"))
        levels = self.method.compute_levels({"daily": short})
        assert len(levels) == 0
