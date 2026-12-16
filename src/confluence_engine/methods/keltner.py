from __future__ import annotations

import pandas as pd

from confluence_engine.methods.registry import register_method
from confluence_engine.models import Level


@register_method("keltner")
class KeltnerChannels:
    """Keltner Channels: EMA center +/- ATR * multiplier."""

    name = "keltner"

    def __init__(self, config: dict):
        self.family = config.get("family", "envelope")
        self.base_weight = config.get("base_weight", 1.0)
        self.timeframes = config.get("timeframes", ["daily"])
        self.ema_period = config.get("ema_period", 20)
        self.atr_period = config.get("atr_period", 10)
        self.multiplier = config.get("multiplier", 1.5)

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        min_bars = max(self.ema_period, self.atr_period)
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or len(df) < min_bars:
                continue

            ema = float(df["close"].ewm(span=self.ema_period, adjust=False).mean().iloc[-1])

            # ATR: average of true range over atr_period
            high = df["high"]
            low = df["low"]
            prev_close = df["close"].shift(1)
            tr = pd.concat([
                high - low,
                (high - prev_close).abs(),
                (low - prev_close).abs(),
            ], axis=1).max(axis=1)
            atr = float(tr.iloc[-self.atr_period:].mean())

            date_str = str(df.index[-1].date())

            levels.append(Level(
                price=round(ema, 2), method=self.name, label="KC Mid",
                timeframe=tf, direction="neutral",
                temporal_origin=date_str, base_weight=self.base_weight,
            ))
            levels.append(Level(
                price=round(ema + self.multiplier * atr, 2), method=self.name,
                label="KC Upper", timeframe=tf, direction="resistance",
                temporal_origin=date_str, base_weight=self.base_weight,
            ))
            levels.append(Level(
                price=round(ema - self.multiplier * atr, 2), method=self.name,
                label="KC Lower", timeframe=tf, direction="support",
                temporal_origin=date_str, base_weight=self.base_weight,
            ))
        return levels
