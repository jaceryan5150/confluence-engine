from __future__ import annotations

import pandas as pd

from confluence_engine.methods.registry import register_method
from confluence_engine.models import Level


@register_method("camarilla")
class Camarilla:
    """Camarilla pivot points: H1-H4, L1-L4."""

    name = "camarilla"

    def __init__(self, config: dict):
        self.family = config.get("family", "pivot")
        self.base_weight = config.get("base_weight", 1.2)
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
        rng = h - l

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
            make(c + rng * 1.1 / 12, "H1", "resistance"),
            make(c + rng * 1.1 / 6,  "H2", "resistance"),
            make(c + rng * 1.1 / 4,  "H3", "resistance"),
            make(c + rng * 1.1 / 2,  "H4", "resistance"),
            make(c - rng * 1.1 / 12, "L1", "support"),
            make(c - rng * 1.1 / 6,  "L2", "support"),
            make(c - rng * 1.1 / 4,  "L3", "support"),
            make(c - rng * 1.1 / 2,  "L4", "support"),
        ]
