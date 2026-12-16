from __future__ import annotations

import logging

import pandas as pd
import pandas_ta as ta

from confluence_engine.models import DetectionConfig, Regime, RegimeState

logger = logging.getLogger(__name__)

_DEFAULT_RANGING = RegimeState(regime="ranging", adx=0.0, atr_ratio=1.0, ma_aligned=False)


def detect_regime(
    daily_df: pd.DataFrame | None,
    config: DetectionConfig,
    atr_series: pd.Series | None = None,
) -> RegimeState:
    """Classify market regime from daily OHLCV. Pure function, no side effects.

    Args:
        daily_df: Daily OHLCV DataFrame. Needs at least config.min_bars rows.
        config: Typed detection configuration.
        atr_series: Pre-computed ATR(14) series to avoid redundant computation.

    Returns:
        RegimeState with detected regime and indicator values.
        Falls back to ranging on insufficient/invalid data.
    """
    # --- Guard: missing or insufficient data ---
    if daily_df is None:
        logger.warning("detect_regime called with None DataFrame, returning default ranging")
        return _DEFAULT_RANGING

    if len(daily_df) < config.min_bars:
        logger.warning(
            "detect_regime: insufficient data (%d bars < %d min_bars), returning default ranging",
            len(daily_df),
            config.min_bars,
        )
        return _DEFAULT_RANGING

    # --- Guard: invalid price data ---
    if (daily_df["close"] <= 0).any():
        logger.warning("detect_regime: found close <= 0, returning default ranging")
        return _DEFAULT_RANGING

    if (daily_df["high"] < daily_df["low"]).any():
        logger.warning("detect_regime: found high < low, returning default ranging")
        return _DEFAULT_RANGING

    # --- Compute ADX(14) ---
    adx_df = ta.adx(daily_df["high"], daily_df["low"], daily_df["close"], length=14)
    adx_value = 0.0
    if adx_df is not None and "ADX_14" in adx_df.columns:
        last_adx = adx_df["ADX_14"].iloc[-1]
        if pd.notna(last_adx):
            adx_value = float(last_adx)

    # --- Compute ATR ratio ---
    if atr_series is None:
        atr_series = ta.atr(daily_df["high"], daily_df["low"], daily_df["close"], length=14)

    atr_ratio = 1.0
    if atr_series is not None and len(atr_series) >= 20:
        current_atr = atr_series.iloc[-1]
        rolling_mean = atr_series.rolling(20).mean().iloc[-1]
        if pd.notna(current_atr) and pd.notna(rolling_mean) and rolling_mean > 0:
            raw_ratio = float(current_atr / rolling_mean)
            atr_ratio = max(0.01, min(100.0, raw_ratio))

    # --- Compute MA alignment ---
    ma_values: list[float] = []
    for p in config.ma_periods:
        ma_last = daily_df["close"].rolling(p).mean().iloc[-1]
        if pd.notna(ma_last):
            ma_values.append(float(ma_last))

    ma_aligned = False
    if len(ma_values) == len(config.ma_periods) and len(ma_values) >= 2:
        ascending = all(ma_values[i] < ma_values[i + 1] for i in range(len(ma_values) - 1))
        descending = all(ma_values[i] > ma_values[i + 1] for i in range(len(ma_values) - 1))
        ma_aligned = ascending or descending

    # --- Classification (priority order) ---
    regime: Regime
    if atr_ratio > config.atr_volatile_threshold:
        regime = "volatile"
    elif atr_ratio < config.atr_compressed_threshold:
        regime = "compressed"
    elif adx_value > config.adx_trending_threshold and ma_aligned:
        regime = "trending"
    elif adx_value < config.adx_ranging_threshold:
        regime = "ranging"
    else:
        regime = "ranging"

    return RegimeState(
        regime=regime,
        adx=round(adx_value, 2),
        atr_ratio=round(atr_ratio, 4),
        ma_aligned=ma_aligned,
    )
