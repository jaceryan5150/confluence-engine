from __future__ import annotations

import pandas as pd

from confluence_engine.methods.registry import register_method
from confluence_engine.models import Level


@register_method("atr_envelopes")
class ATREnvelopes:
    """ATR Envelopes: current close +/- N * ATR."""

    name = "atr_envelopes"

    def __init__(self, config: dict):
        self.family = config.get("family", "envelope")
        self.base_weight = config.get("base_weight", 0.9)
        self.timeframes = config.get("timeframes", ["daily"])
        self.atr_period = config.get("atr_period", 14)
        self.multipliers = config.get("multipliers", [1, 2])

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or len(df) < self.atr_period + 1:
                continue

            close = float(df["close"].iloc[-1])
            date_str = str(df.index[-1].date())

            # True Range
            high = df["high"]
            low = df["low"]
            prev_close = df["close"].shift(1)
            tr = pd.concat([
                high - low,
                (high - prev_close).abs(),
                (low - prev_close).abs(),
            ], axis=1).max(axis=1)
            atr = float(tr.iloc[-self.atr_period:].mean())

            levels.append(Level(
                price=round(close, 2), method=self.name, label="ATR Center",
                timeframe=tf, direction="neutral",
                temporal_origin=date_str, base_weight=self.base_weight,
            ))

            for m in self.multipliers:
                levels.append(Level(
                    price=round(close + m * atr, 2), method=self.name,
                    label=f"+{m} ATR", timeframe=tf, direction="resistance",
                    temporal_origin=date_str, base_weight=self.base_weight,
                ))
                levels.append(Level(
                    price=round(close - m * atr, 2), method=self.name,
                    label=f"-{m} ATR", timeframe=tf, direction="support",
                    temporal_origin=date_str, base_weight=self.base_weight,
                ))
        return levels
