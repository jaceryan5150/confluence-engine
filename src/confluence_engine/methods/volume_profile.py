from __future__ import annotations

import numpy as np
import pandas as pd

from confluence_engine.methods.registry import register_method
from confluence_engine.models import Level


@register_method("volume_profile")
class VolumeProfile:
    """Volume Profile: POC, Value Area High, Value Area Low."""

    name = "volume_profile"

    def __init__(self, config: dict):
        self.family = config.get("family", "volume")
        self.base_weight = config.get("base_weight", 1.3)
        self.timeframes = config.get("timeframes", ["intraday", "daily"])
        self.lookback = config.get("lookback", 30)
        self.value_area_pct = config.get("value_area_pct", 0.7)

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or len(df) < 5:
                continue

            window = df.iloc[-min(self.lookback, len(df)):]
            result = self._compute_profile(window, tf)
            if result:
                return result
        return []

    def _compute_profile(self, df: pd.DataFrame, tf: str) -> list[Level]:
        typical = (df["high"] + df["low"] + df["close"]) / 3
        price_min = float(typical.min())
        price_max = float(typical.max())
        price_range = price_max - price_min

        if price_range < 0.01:
            return []

        n_bins = max(20, int(price_range / (price_range / 50)))
        n_bins = min(n_bins, 100)
        bin_edges = np.linspace(price_min, price_max, n_bins + 1)
        bin_centers = (bin_edges[:-1] + bin_edges[1:]) / 2

        volume_by_bin = np.zeros(n_bins)
        for i, (_, row) in enumerate(df.iterrows()):
            tp = float(typical.iloc[i])
            vol = float(row["volume"])
            idx = int(np.clip(np.searchsorted(bin_edges, tp) - 1, 0, n_bins - 1))
            volume_by_bin[idx] += vol

        poc_idx = int(np.argmax(volume_by_bin))
        poc_price = float(bin_centers[poc_idx])

        # Value area: expand outward from POC until value_area_pct of volume
        total_vol = volume_by_bin.sum()
        if total_vol == 0:
            return []

        target_vol = total_vol * self.value_area_pct
        area_vol = volume_by_bin[poc_idx]
        lo_idx, hi_idx = poc_idx, poc_idx

        while area_vol < target_vol and (lo_idx > 0 or hi_idx < n_bins - 1):
            expand_up = volume_by_bin[hi_idx + 1] if hi_idx < n_bins - 1 else 0
            expand_down = volume_by_bin[lo_idx - 1] if lo_idx > 0 else 0
            if expand_up >= expand_down and hi_idx < n_bins - 1:
                hi_idx += 1
                area_vol += volume_by_bin[hi_idx]
            elif lo_idx > 0:
                lo_idx -= 1
                area_vol += volume_by_bin[lo_idx]
            else:
                hi_idx += 1
                area_vol += volume_by_bin[hi_idx]

        vah = float(bin_centers[hi_idx])
        val = float(bin_centers[lo_idx])
        date_str = str(df.index[-1].date()) if hasattr(df.index[-1], 'date') else str(df.index[-1])

        return [
            Level(price=round(poc_price, 2), method=self.name, label="POC",
                  timeframe=tf, direction="neutral",
                  temporal_origin=date_str, base_weight=self.base_weight),
            Level(price=round(vah, 2), method=self.name, label="VAH",
                  timeframe=tf, direction="resistance",
                  temporal_origin=date_str, base_weight=self.base_weight),
            Level(price=round(val, 2), method=self.name, label="VAL",
                  timeframe=tf, direction="support",
                  temporal_origin=date_str, base_weight=self.base_weight),
        ]
