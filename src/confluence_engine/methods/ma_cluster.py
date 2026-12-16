from __future__ import annotations

import pandas as pd

from confluence_engine.methods.registry import register_method
from confluence_engine.models import Level


@register_method("ma_cluster")
class MACluster:
    """Moving Average Cluster: SMA at multiple periods as S/R levels."""

    name = "ma_cluster"

    def __init__(self, config: dict):
        self.family = config.get("family", "moving_average")
        self.base_weight = config.get("base_weight", 0.8)
        self.timeframes = config.get("timeframes", ["daily"])
        self.periods = config.get("periods", [9, 21, 50, 100, 200])

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or df.empty:
                continue

            current_price = float(df["close"].iloc[-1])
            date_str = str(df.index[-1].date())

            for period in self.periods:
                if len(df) < period:
                    continue
                sma = float(df["close"].iloc[-period:].mean())
                direction = "support" if sma < current_price else "resistance"

                levels.append(Level(
                    price=round(sma, 2), method=self.name,
                    label=f"SMA {period}", timeframe=tf, direction=direction,
                    temporal_origin=date_str, base_weight=self.base_weight,
                ))
        return levels
