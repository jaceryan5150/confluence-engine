import pandas as pd

from confluence_engine.methods.fibonacci import FibonacciRetracements


class TestFibonacciRetracements:
    def setup_method(self):
        self.method = FibonacciRetracements(config={
            "base_weight": 1.1,
            "family": "fibonacci",
            "timeframes": ["daily"],
            "lookback": 50,
        })

    def test_produces_5_levels(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]
        assert len(daily) == 5  # 23.6%, 38.2%, 50%, 61.8%, 78.6%

    def test_levels_between_high_and_low(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        df = extended_ohlcv_dict["daily"]
        lookback = df.iloc[-50:]
        swing_high = float(lookback["high"].max())
        swing_low = float(lookback["low"].min())
        for l in levels:
            assert swing_low <= l.price <= swing_high

    def test_fib_382_correct(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        df = extended_ohlcv_dict["daily"]
        lookback = df.iloc[-50:]
        swing_high = float(lookback["high"].max())
        swing_low = float(lookback["low"].min())
        rng = swing_high - swing_low
        fib_382 = next(l for l in levels if l.label == "Fib 38.2%")
        expected = swing_high - rng * 0.382
        assert abs(fib_382.price - expected) < 0.01

    def test_labels_correct(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        labels = {l.label for l in levels}
        assert labels == {"Fib 23.6%", "Fib 38.2%", "Fib 50%", "Fib 61.8%", "Fib 78.6%"}

    def test_weight_from_config(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        assert all(l.base_weight == 1.1 for l in levels)

    def test_insufficient_data_returns_empty(self):
        short = pd.DataFrame({
            "open": [100.0] * 5, "high": [105.0] * 5,
            "low": [95.0] * 5, "close": [102.0] * 5,
            "volume": [1000] * 5,
        }, index=pd.date_range("2026-01-01", periods=5, freq="B"))
        levels = self.method.compute_levels({"daily": short})
        assert len(levels) == 0
