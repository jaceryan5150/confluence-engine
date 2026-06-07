from __future__ import annotations

import pandas as pd

from confluence_engine.methods.registry import register_method
from confluence_engine.models import Level

FIB_RATIOS = [
    (0.236, "Fib 23.6%"),
    (0.382, "Fib 38.2%"),
    (0.500, "Fib 50%"),
    (0.618, "Fib 61.8%"),
    (0.786, "Fib 78.6%"),
]


@register_method("fibonacci")
class FibonacciRetracements:
    """Fibonacci retracement levels from swing high/low."""

    name = "fibonacci"

    def __init__(self, config: dict):
        self.family = config.get("family", "fibonacci")
        self.base_weight = config.get("base_weight", 1.1)
        self.timeframes = config.get("timeframes", ["daily", "weekly"])
        self.lookback = config.get("lookback", 50)

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or len(df) < self.lookback:
                continue

            window = df.iloc[-self.lookback:]
            swing_high = float(window["high"].max())
            swing_low = float(window["low"].min())
            rng = swing_high - swing_low
            current_close = float(df["close"].iloc[-1])
            date_str = str(df.index[-1].date())

            if rng < 0.01:
                continue

            for ratio, label in FIB_RATIOS:
                price = swing_high - rng * ratio
                direction = "support" if price < current_close else "resistance"
                levels.append(Level(
                    price=round(price, 2), method=self.name, label=label,
                    timeframe=tf, direction=direction,
                    temporal_origin=date_str, base_weight=self.base_weight,
                ))
        return levels
