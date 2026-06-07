from __future__ import annotations

import pandas as pd

from confluence_engine.methods.registry import register_method
from confluence_engine.models import Level


@register_method("prior_session")
class PriorSession:
    """Prior session high/low/close: PDH, PDL, PDC, PWH, PWL, PWC, PMH, PML, PMC."""

    name = "prior_session"

    TIMEFRAME_MAP = {
        "prior_day": ("daily", "PD"),
        "prior_week": ("weekly", "PW"),
        "prior_month": ("monthly", "PM"),
    }

    def __init__(self, config: dict):
        self.family = config.get("family", "session")
        self.base_weight = config.get("base_weight", 1.0)
        self.sessions = config.get("sessions", ["prior_day"])

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        for session in self.sessions:
            mapping = self.TIMEFRAME_MAP.get(session)
            if mapping is None:
                continue
            tf_key, prefix = mapping
            df = ohlcv.get(tf_key)
            if df is None or len(df) < 2:
                # Need at least 2 bars to get "prior"
                if df is not None and len(df) == 1:
                    row = df.iloc[0]
                    date_str = str(df.index[0].date())
                else:
                    continue
            else:
                row = df.iloc[-2]
                date_str = str(df.index[-2].date())

            h, l, c = float(row["high"]), float(row["low"]), float(row["close"])

            levels.extend([
                Level(
                    price=round(h, 2), method=self.name, label=f"{prefix}H",
                    timeframe=tf_key, direction="resistance",
                    temporal_origin=date_str, base_weight=self.base_weight,
                ),
                Level(
                    price=round(l, 2), method=self.name, label=f"{prefix}L",
                    timeframe=tf_key, direction="support",
                    temporal_origin=date_str, base_weight=self.base_weight,
                ),
                Level(
                    price=round(c, 2), method=self.name, label=f"{prefix}C",
                    timeframe=tf_key, direction="neutral",
                    temporal_origin=date_str, base_weight=self.base_weight,
                ),
            ])
        return levels
