from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Literal

import pandas as pd
import pandas_ta as ta

logger = logging.getLogger(__name__)

StructureSuggestion = Literal["iron_condor", "calendar", "butterfly"]

# Scoring thresholds — tuned so tight ranges score near 100, strong trends near 0.
# Each metric contributes up to 20 points (5 metrics × 20 = 100 max).
_RANGE_PCT_TIERS = [3.0, 5.0, 8.0, 12.0]   # lower is better
_BB_WIDTH_TIERS = [0.02, 0.04, 0.06, 0.10]  # lower is better
_ATR_PCT_TIERS = [0.8, 1.5, 2.5, 4.0]       # lower is better
_REVERSION_TIERS = [0.6, 0.45, 0.3, 0.15]   # higher is better
_DAYS_TIERS = [20, 15, 10, 5]               # higher is better


def _score_metric_lower_better(value: float, tiers: list[float]) -> int:
    """Map a value to 0-20 where lower values are better.

    tiers: [excellent, good, fair, poor] thresholds.
    Returns 20 if <= excellent, 16 if <= good, 12 if <= fair, 8 if <= poor, else 0.
    """
    points = [20, 16, 12, 8, 0]
    for threshold, score in zip(tiers, points[:-1]):
        if value <= threshold:
            return score
    return 0


def _score_metric_higher_better(value: float, tiers: list[float]) -> int:
    """Map a value to 0-20 where higher values are better.

    tiers: [excellent, good, fair, poor] thresholds (descending).
    Returns 20 if >= excellent, 16 if >= good, 12 if >= fair, 8 if >= poor, else 0.
    """
    points = [20, 16, 12, 8, 0]
    for threshold, score in zip(tiers, points[:-1]):
        if value >= threshold:
            return score
    return 0


@dataclass(frozen=True)
class RangeAnalysis:
    """Composite range quality score and boundary info for options structure selection."""

    # Core metrics
    range_pct: float
    """(max_high - min_low) / avg_close * 100 over lookback period."""

    bollinger_width: float
    """(BB_upper - BB_lower) / BB_middle — normalized band width."""

    atr_pct: float
    """ATR(14) / close * 100 — volatility as % of price."""

    mean_reversion: float
    """Frequency of price crossing back through SMA after touching range edge (0-1)."""

    days_in_range: int
    """Consecutive days price stayed within detected range (with 0.5 ATR buffer)."""

    # Boundaries
    range_high: float
    """Upper boundary of the detected price range."""

    range_low: float
    """Lower boundary of the detected price range."""

    gravity_center: float
    """SMA of the lookback window — the price magnetic center."""

    # Composite
    range_score: int
    """0-100 composite score. Higher = better range candidate."""

    suggested_structure: StructureSuggestion
    """Recommended options structure given current range characteristics."""


def analyze_range(df: pd.DataFrame, lookback: int = 30) -> RangeAnalysis:
    """Analyze price action for range-bound behavior and options structure suitability.

    Args:
        df: OHLCV DataFrame with columns: open, high, low, close, volume.
            Index should be a DatetimeIndex. Must have at least ``lookback`` rows.
        lookback: Number of recent bars to analyze. Defaults to 30.

    Returns:
        RangeAnalysis with all metrics and a 0-100 composite score.
    """
    # Use only the lookback window
    window = df.iloc[-lookback:].copy()

    avg_close = float(window["close"].mean())
    last_close = float(window["close"].iloc[-1])

    # --- 1. range_pct ---
    max_high = float(window["high"].max())
    min_low = float(window["low"].min())
    range_pct = (max_high - min_low) / avg_close * 100.0 if avg_close > 0 else 0.0

    # --- 2. bollinger_width ---
    # Use up to 20-period BB on available window data; fall back to window-length if shorter
    bb_len = min(20, len(window))
    bbands = ta.bbands(window["close"], length=bb_len)
    bollinger_width = 0.0
    if bbands is not None:
        upper_col = f"BBU_{bb_len}_2.0"
        lower_col = f"BBL_{bb_len}_2.0"
        mid_col = f"BBM_{bb_len}_2.0"
        if all(c in bbands.columns for c in (upper_col, lower_col, mid_col)):
            last_upper = bbands[upper_col].iloc[-1]
            last_lower = bbands[lower_col].iloc[-1]
            last_mid = bbands[mid_col].iloc[-1]
            all_valid = pd.notna(last_upper) and pd.notna(last_lower) and pd.notna(last_mid)
            if all_valid and last_mid > 0:
                bollinger_width = float((last_upper - last_lower) / last_mid)

    # --- 3. atr_pct ---
    atr_series = ta.atr(window["high"], window["low"], window["close"], length=min(14, len(window)))
    atr_value = 0.0
    if atr_series is not None:
        last_atr = atr_series.iloc[-1]
        if pd.notna(last_atr) and last_close > 0:
            atr_value = float(last_atr)
    atr_pct = atr_value / last_close * 100.0 if last_close > 0 else 0.0

    # --- 4. gravity_center (SMA) ---
    gravity_center = avg_close

    # --- 5. range boundaries (with ATR buffer for days_in_range) ---
    range_high = max_high
    range_low = min_low

    # --- 6. mean_reversion ---
    # Measure how often price crosses back through SMA after touching a range edge.
    # "Touching edge" = high > (range_high - 0.25 ATR) or low < (range_low + 0.25 ATR).
    # "Crossing back through SMA" = close crosses gravity_center within 2 bars after touching.
    mean_reversion = _compute_mean_reversion(
        window, gravity_center, range_high, range_low, atr_value
    )

    # --- 7. days_in_range ---
    # Count consecutive days (looking backwards from most recent) within range + 0.5 ATR buffer.
    days_in_range = _compute_days_in_range(window, range_high, range_low, atr_value)

    # --- 8. Composite score (5 metrics × 20 points = 100 max) ---
    s_range = _score_metric_lower_better(range_pct, _RANGE_PCT_TIERS)
    s_bb = _score_metric_lower_better(bollinger_width, _BB_WIDTH_TIERS)
    s_atr = _score_metric_lower_better(atr_pct, _ATR_PCT_TIERS)
    s_reversion = _score_metric_higher_better(mean_reversion, _REVERSION_TIERS)
    s_days = _score_metric_higher_better(days_in_range, _DAYS_TIERS)
    range_score = s_range + s_bb + s_atr + s_reversion + s_days

    # --- 9. Suggested structure ---
    suggested_structure = _suggest_structure(
        range_score=range_score,
        bollinger_width=bollinger_width,
        atr_pct=atr_pct,
        last_close=last_close,
        gravity_center=gravity_center,
        atr_value=atr_value,
    )

    return RangeAnalysis(
        range_pct=round(range_pct, 2),
        bollinger_width=round(bollinger_width, 4),
        atr_pct=round(atr_pct, 2),
        mean_reversion=round(mean_reversion, 3),
        days_in_range=days_in_range,
        range_high=round(range_high, 2),
        range_low=round(range_low, 2),
        gravity_center=round(gravity_center, 2),
        range_score=range_score,
        suggested_structure=suggested_structure,
    )


def _compute_mean_reversion(
    window: pd.DataFrame,
    gravity_center: float,
    range_high: float,
    range_low: float,
    atr_value: float,
) -> float:
    """Compute the mean-reversion frequency.

    Counts bars where price touches a range edge (within 0.25 ATR of boundary),
    then checks if price crosses back through the gravity center within the next
    2 bars. Returns fraction of edge touches that resulted in reversion (0-1).
    """
    if len(window) < 3:
        return 0.0

    edge_buffer = 0.25 * atr_value if atr_value > 0 else (range_high - range_low) * 0.05

    touches = 0
    reversions = 0
    closes = window["close"].values
    highs = window["high"].values
    lows = window["low"].values
    n = len(closes)

    for i in range(n - 2):
        touched_top = highs[i] >= (range_high - edge_buffer)
        touched_bottom = lows[i] <= (range_low + edge_buffer)
        if not (touched_top or touched_bottom):
            continue

        touches += 1
        # Check if price crossed back through gravity_center in next 1-2 bars
        reverted = False
        for j in range(i + 1, min(i + 3, n)):
            if touched_top and closes[j] <= gravity_center:
                reverted = True
                break
            if touched_bottom and closes[j] >= gravity_center:
                reverted = True
                break
        if reverted:
            reversions += 1

    if touches == 0:
        return 0.0
    return reversions / touches


def _compute_days_in_range(
    window: pd.DataFrame,
    range_high: float,
    range_low: float,
    atr_value: float,
) -> int:
    """Count consecutive days (backwards from most recent) within range + 0.5 ATR buffer."""
    buffer = 0.5 * atr_value if atr_value > 0 else (range_high - range_low) * 0.05

    upper_bound = range_high + buffer
    lower_bound = range_low - buffer

    highs = window["high"].values[::-1]  # most recent first
    lows = window["low"].values[::-1]

    count = 0
    for h, lo in zip(highs, lows):
        if h <= upper_bound and lo >= lower_bound:
            count += 1
        else:
            break
    return count


def get_next_earnings(symbol: str) -> str | None:
    """Get next earnings date for a symbol. Returns ISO date string or None."""
    import yfinance as yf
    try:
        ticker = yf.Ticker(symbol)
        cal = ticker.calendar
        if cal is not None and not cal.empty:
            # calendar is a DataFrame with dates
            if hasattr(cal, 'iloc'):
                # Try to get Earnings Date
                if 'Earnings Date' in cal.index:
                    dates = cal.loc['Earnings Date']
                    if hasattr(dates, 'iloc') and len(dates) > 0:
                        return str(dates.iloc[0].date()) if hasattr(dates.iloc[0], 'date') else str(dates.iloc[0])
        # Alternative: try earnings_dates attribute
        earnings = ticker.earnings_dates
        if earnings is not None and not earnings.empty:
            from datetime import datetime, timezone
            future = earnings.index[earnings.index >= datetime.now(timezone.utc)]
            if len(future) > 0:
                return str(future[0].date())
    except Exception:
        pass
    return None


def _suggest_structure(
    range_score: int,
    bollinger_width: float,
    atr_pct: float,
    last_close: float,
    gravity_center: float,
    atr_value: float,
) -> StructureSuggestion:
    """Select options structure based on range quality and price location.

    butterfly: very tight range — score >= 85, BB width < 0.03, ATR% < 1.5
    calendar: price is near the gravity center — distance < 0.5 ATR
    iron_condor: default for normal range conditions
    """
    if range_score >= 85 and bollinger_width < 0.03 and atr_pct < 1.5:
        return "butterfly"

    distance_to_center = abs(last_close - gravity_center)
    if atr_value > 0 and distance_to_center < 0.5 * atr_value:
        return "calendar"

    return "iron_condor"
