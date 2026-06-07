import numpy as np
import pandas as pd
import pytest

from confluence_engine.models import DetectionConfig, RegimeState


@pytest.fixture
def daily_ohlcv() -> pd.DataFrame:
    """5 days of synthetic ES futures daily data."""
    return pd.DataFrame({
        "open":   [6800.0, 6820.0, 6810.0, 6830.0, 6825.0],
        "high":   [6840.0, 6850.0, 6845.0, 6860.0, 6855.0],
        "low":    [6790.0, 6800.0, 6795.0, 6810.0, 6805.0],
        "close":  [6820.0, 6810.0, 6830.0, 6825.0, 6840.0],
        "volume": [100000, 120000, 110000, 130000, 115000],
    }, index=pd.date_range("2026-03-03", periods=5, freq="B"))


@pytest.fixture
def weekly_ohlcv() -> pd.DataFrame:
    """2 weeks of synthetic ES futures weekly data."""
    return pd.DataFrame({
        "open":   [6780.0, 6800.0],
        "high":   [6860.0, 6870.0],
        "low":    [6750.0, 6790.0],
        "close":  [6820.0, 6840.0],
        "volume": [500000, 550000],
    }, index=pd.date_range("2026-02-24", periods=2, freq="W-FRI"))


@pytest.fixture
def monthly_ohlcv() -> pd.DataFrame:
    """1 month of synthetic ES futures monthly data."""
    return pd.DataFrame({
        "open":   [6700.0],
        "high":   [6870.0],
        "low":    [6650.0],
        "close":  [6840.0],
        "volume": [2000000],
    }, index=pd.date_range("2026-02-28", periods=1, freq="ME"))


@pytest.fixture
def ohlcv_dict(daily_ohlcv, weekly_ohlcv, monthly_ohlcv) -> dict[str, pd.DataFrame]:
    """Complete OHLCV dict as methods receive it."""
    return {
        "daily": daily_ohlcv,
        "weekly": weekly_ohlcv,
        "monthly": monthly_ohlcv,
    }


@pytest.fixture
def extended_daily_ohlcv() -> pd.DataFrame:
    """200 days of synthetic ES futures daily data for long-lookback methods."""
    np.random.seed(42)
    n = 200
    base = 6500.0
    closes = base + np.cumsum(np.random.randn(n) * 5)
    return pd.DataFrame({
        "open": closes - np.random.rand(n) * 10,
        "high": closes + np.abs(np.random.randn(n)) * 15,
        "low": closes - np.abs(np.random.randn(n)) * 15,
        "close": closes,
        "volume": np.random.randint(80000, 150000, n),
    }, index=pd.date_range("2025-06-01", periods=n, freq="B"))


@pytest.fixture
def extended_ohlcv_dict(extended_daily_ohlcv, weekly_ohlcv) -> dict[str, pd.DataFrame]:
    """OHLCV dict with 200-bar daily data for long-lookback methods."""
    return {"daily": extended_daily_ohlcv, "weekly": weekly_ohlcv}


# --- Regime-specific OHLCV fixtures ---


def _make_ohlcv(n: int, base: float, trend: float = 0.0,
                volatility: float = 10.0, seed: int = 42) -> pd.DataFrame:
    """Generate synthetic OHLCV with controllable trend and volatility."""
    rng = np.random.RandomState(seed)
    closes = np.zeros(n)
    closes[0] = base
    for i in range(1, n):
        closes[i] = closes[i - 1] + trend + rng.randn() * volatility
    return pd.DataFrame({
        "open": closes - rng.rand(n) * volatility * 0.5,
        "high": closes + np.abs(rng.randn(n)) * volatility,
        "low": closes - np.abs(rng.randn(n)) * volatility,
        "close": closes,
        "volume": rng.randint(80000, 150000, n),
    }, index=pd.date_range("2025-06-01", periods=n, freq="B"))


@pytest.fixture
def trending_daily_ohlcv() -> pd.DataFrame:
    """60 bars with strong uptrend — produces high ADX, aligned MAs."""
    return _make_ohlcv(n=60, base=6000.0, trend=15.0, volatility=8.0, seed=10)


@pytest.fixture
def ranging_daily_ohlcv() -> pd.DataFrame:
    """60 bars with no trend — produces low ADX, tangled MAs."""
    return _make_ohlcv(n=60, base=6500.0, trend=0.0, volatility=10.0, seed=20)


@pytest.fixture
def volatile_daily_ohlcv() -> pd.DataFrame:
    """60 bars with high volatility — ATR ratio > 1.3."""
    rng = np.random.RandomState(30)
    n = 60
    base = 6500.0
    closes = np.zeros(n)
    closes[0] = base
    # First 40 bars low vol, last 20 bars spike vol (drives ATR ratio up)
    for i in range(1, 40):
        closes[i] = closes[i - 1] + rng.randn() * 5
    for i in range(40, n):
        closes[i] = closes[i - 1] + rng.randn() * 40
    return pd.DataFrame({
        "open": closes - rng.rand(n) * 5,
        "high": closes + np.abs(rng.randn(n)) * np.where(np.arange(n) < 40, 8, 50),
        "low": closes - np.abs(rng.randn(n)) * np.where(np.arange(n) < 40, 8, 50),
        "close": closes,
        "volume": rng.randint(80000, 200000, n),
    }, index=pd.date_range("2025-06-01", periods=n, freq="B"))


@pytest.fixture
def compressed_daily_ohlcv() -> pd.DataFrame:
    """60 bars with decreasing volatility — ATR ratio < 0.7."""
    rng = np.random.RandomState(40)
    n = 60
    base = 6500.0
    closes = np.zeros(n)
    closes[0] = base
    # First 40 bars normal vol, last 20 bars very tight
    for i in range(1, 40):
        closes[i] = closes[i - 1] + rng.randn() * 15
    for i in range(40, n):
        closes[i] = closes[i - 1] + rng.randn() * 2
    return pd.DataFrame({
        "open": closes - rng.rand(n) * 2,
        "high": closes + np.abs(rng.randn(n)) * np.where(np.arange(n) < 40, 15, 3),
        "low": closes - np.abs(rng.randn(n)) * np.where(np.arange(n) < 40, 15, 3),
        "close": closes,
        "volume": rng.randint(80000, 150000, n),
    }, index=pd.date_range("2025-06-01", periods=n, freq="B"))


@pytest.fixture
def default_detection_config() -> DetectionConfig:
    return DetectionConfig()


def make_regime_state(
    regime: str = "ranging",
    adx: float = 15.0,
    atr_ratio: float = 1.0,
    ma_aligned: bool = False,
) -> RegimeState:
    """Test helper for creating RegimeState instances."""
    return RegimeState(regime=regime, adx=adx, atr_ratio=atr_ratio, ma_aligned=ma_aligned)
