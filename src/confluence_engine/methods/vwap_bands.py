from __future__ import annotations

import numpy as np
import pandas as pd

from confluence_engine.methods.registry import register_method
from confluence_engine.models import Level


@register_method("vwap_bands")
class VWAPBands:
    """VWAP with standard deviation bands. Uses intraday data for accuracy."""

    name = "vwap_bands"

    def __init__(self, config: dict):
        self.family = config.get("family", "volume")
        self.base_weight = config.get("base_weight", 1.3)
        self.timeframes = config.get("timeframes", ["intraday"])
        self.std_devs = config.get("std_devs", [1, 2, 3])

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or df.empty:
                continue

            typical = (df["high"] + df["low"] + df["close"]) / 3
            cum_vol = df["volume"].cumsum()
            cum_tp_vol = (typical * df["volume"]).cumsum()

            vwap = float(cum_tp_vol.iloc[-1] / cum_vol.iloc[-1])

            # Standard deviation of typical price from VWAP, volume-weighted
            variance = ((typical - vwap) ** 2 * df["volume"]).cumsum() / cum_vol
            std = float(np.sqrt(variance.iloc[-1]))

            date_str = str(df.index[-1].date())

            levels.append(Level(
                price=round(vwap, 2),
                method=self.name,
                label="VWAP",
                timeframe=tf,
                direction="neutral",
                temporal_origin=date_str,
                base_weight=self.base_weight,
            ))

            for n in self.std_devs:
                levels.append(Level(
                    price=round(vwap + n * std, 2),
                    method=self.name,
                    label=f"VWAP+{n}σ",
                    timeframe=tf,
                    direction="resistance",
                    temporal_origin=date_str,
                    base_weight=self.base_weight,
                ))
                levels.append(Level(
                    price=round(vwap - n * std, 2),
                    method=self.name,
                    label=f"VWAP-{n}σ",
                    timeframe=tf,
                    direction="support",
                    temporal_origin=date_str,
                    base_weight=self.base_weight,
                ))

        return levels
