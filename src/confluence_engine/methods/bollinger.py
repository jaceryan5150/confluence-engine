from __future__ import annotations

import pandas as pd

from confluence_engine.methods.registry import register_method
from confluence_engine.models import Level


@register_method("bollinger")
class BollingerBands:
    """Bollinger Bands: SMA +/- N standard deviations."""

    name = "bollinger"

    def __init__(self, config: dict):
        self.family = config.get("family", "envelope")
        self.base_weight = config.get("base_weight", 1.0)
        self.timeframes = config.get("timeframes", ["daily"])
        self.period = config.get("period", 20)
        self.std_dev = config.get("std_dev", 2.0)

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or len(df) < self.period:
                continue

            closes = df["close"].iloc[-self.period:]
            sma = float(closes.mean())
            std = float(closes.std(ddof=0))
            date_str = str(df.index[-1].date())

            levels.append(Level(
                price=round(sma, 2), method=self.name, label="BB Mid",
                timeframe=tf, direction="neutral",
                temporal_origin=date_str, base_weight=self.base_weight,
            ))
            levels.append(Level(
                price=round(sma + self.std_dev * std, 2), method=self.name,
                label="BB Upper", timeframe=tf, direction="resistance",
                temporal_origin=date_str, base_weight=self.base_weight,
            ))
            levels.append(Level(
                price=round(sma - self.std_dev * std, 2), method=self.name,
                label="BB Lower", timeframe=tf, direction="support",
                temporal_origin=date_str, base_weight=self.base_weight,
            ))
        return levels
