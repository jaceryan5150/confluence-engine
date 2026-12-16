from __future__ import annotations

import pandas as pd

from confluence_engine.methods.registry import register_method
from confluence_engine.models import Level


@register_method("standard_pivots")
class StandardPivots:
    """Classic floor trader pivot points: PP, R1-R3, S1-S3."""

    name = "standard_pivots"

    def __init__(self, config: dict):
        self.family = config.get("family", "pivot")
        self.base_weight = config.get("base_weight", 1.0)
        self.timeframes = config.get("timeframes", ["daily"])

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or df.empty:
                continue
            row = df.iloc[-1]
            h, l, c = float(row["high"]), float(row["low"]), float(row["close"])
            date_str = str(df.index[-1].date())
            levels.extend(self._compute(h, l, c, tf, date_str))
        return levels

    def _compute(self, h: float, l: float, c: float, tf: str, date: str) -> list[Level]:
        pp = (h + l + c) / 3
        r1 = 2 * pp - l
        s1 = 2 * pp - h
        r2 = pp + (h - l)
        s2 = pp - (h - l)
        r3 = h + 2 * (pp - l)
        s3 = l - 2 * (h - pp)

        def make(price: float, label: str, direction: str) -> Level:
            return Level(
                price=round(price, 2),
                method=self.name,
                label=label,
                timeframe=tf,
                direction=direction,
                temporal_origin=date,
                base_weight=self.base_weight,
            )

        return [
            make(pp, "PP", "neutral"),
            make(r1, "R1", "resistance"),
            make(r2, "R2", "resistance"),
            make(r3, "R3", "resistance"),
            make(s1, "S1", "support"),
            make(s2, "S2", "support"),
            make(s3, "S3", "support"),
        ]
