from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from confluence_engine.engine.range_analyzer import RangeAnalysis, analyze_range


@pytest.fixture
def sideways_ohlcv() -> pd.DataFrame:
    """30 days of price action in a tight 5% range — ideal condor candidate."""
    np.random.seed(42)
    n = 30
    base = 100.0
    closes = base + np.random.uniform(-2.5, 2.5, n)
    return pd.DataFrame(
        {
            "open": closes + np.random.uniform(-0.5, 0.5, n),
            "high": closes + np.random.uniform(0.5, 2.0, n),
            "low": closes - np.random.uniform(0.5, 2.0, n),
            "close": closes,
            "volume": np.random.randint(50000, 200000, n),
        },
        index=pd.date_range("2026-02-27", periods=n, freq="B"),
    )


@pytest.fixture
def trending_ohlcv() -> pd.DataFrame:
    """30 days of strong uptrend — bad condor candidate."""
    n = 30
    closes = 100.0 + np.arange(n) * 2.0
    return pd.DataFrame(
        {
            "open": closes - 0.5,
            "high": closes + 1.5,
            "low": closes - 1.5,
            "close": closes,
            "volume": np.random.randint(50000, 200000, n),
        },
        index=pd.date_range("2026-02-27", periods=n, freq="B"),
    )


def test_analyze_range_returns_analysis(sideways_ohlcv):
    result = analyze_range(sideways_ohlcv, lookback=30)
    assert isinstance(result, RangeAnalysis)
    assert 0 <= result.range_score <= 100
    assert result.range_pct > 0
    assert result.range_high > result.range_low
    assert result.gravity_center > 0


def test_sideways_scores_higher_than_trending(sideways_ohlcv, trending_ohlcv):
    sideways = analyze_range(sideways_ohlcv, lookback=30)
    trending = analyze_range(trending_ohlcv, lookback=30)
    assert sideways.range_score > trending.range_score


def test_range_boundaries(sideways_ohlcv):
    result = analyze_range(sideways_ohlcv, lookback=30)
    assert result.range_high >= result.range_low
    assert result.range_low <= result.gravity_center <= result.range_high


def test_suggested_structure_is_valid(sideways_ohlcv):
    result = analyze_range(sideways_ohlcv, lookback=30)
    assert result.suggested_structure in ("iron_condor", "calendar", "butterfly")


def test_lookback_limits_data(sideways_ohlcv):
    short = analyze_range(sideways_ohlcv, lookback=10)
    full = analyze_range(sideways_ohlcv, lookback=30)
    assert short.days_in_range <= 10
