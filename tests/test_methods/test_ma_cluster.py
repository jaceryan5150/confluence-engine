import pandas as pd

from confluence_engine.methods.ma_cluster import MACluster


class TestMACluster:
    def setup_method(self):
        self.method = MACluster(config={
            "base_weight": 0.8,
            "family": "moving_average",
            "timeframes": ["daily"],
            "periods": [9, 21, 50, 100, 200],
        })

    def test_produces_5_levels(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        assert len(levels) == 5  # one per MA period

    def test_sma_values_correct(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        df = extended_ohlcv_dict["daily"]
        sma9 = next(l for l in levels if l.label == "SMA 9")
        expected = float(df["close"].iloc[-9:].mean())
        assert abs(sma9.price - expected) < 0.01

    def test_direction_based_on_price(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        df = extended_ohlcv_dict["daily"]
        current_price = float(df["close"].iloc[-1])
        for l in levels:
            if l.price < current_price:
                assert l.direction == "support"
            else:
                assert l.direction == "resistance"

    def test_skips_periods_exceeding_data(self):
        short = pd.DataFrame({
            "open": [100.0] * 15, "high": [105.0] * 15,
            "low": [95.0] * 15, "close": [102.0] * 15,
            "volume": [1000] * 15,
        }, index=pd.date_range("2026-01-01", periods=15, freq="B"))
        levels = self.method.compute_levels({"daily": short})
        # Only SMA 9 has enough data (15 >= 9), others need more
        assert len(levels) == 1
        assert levels[0].label == "SMA 9"

    def test_weight_from_config(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        assert all(l.base_weight == 0.8 for l in levels)
