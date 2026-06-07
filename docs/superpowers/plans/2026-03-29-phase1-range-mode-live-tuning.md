# Phase 1: Range Analyzer + Live Tuning — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add Range mode (sideways stock analyzer with options structure suggestions) and live parameter tuning to the Confluence Engine dashboard.

**Architecture:** Two new backend modules (`range_analyzer.py` for range scoring, `options_math.py` for Black-Scholes P&L computation) exposed via two new API endpoints. Frontend adds a mode toggle, range chart overlay, structure panel with P&L diagram, and a tuning sidebar with sliders. Override state lives in Zustand store and rides on API requests as query params. All personal data stays client-side.

**Tech Stack:** Python (pandas, scipy for Black-Scholes), FastAPI, React 19, Zustand, lightweight-charts, Tailwind CSS

**Spec:** `docs/superpowers/specs/2026-03-29-range-mode-live-tuning-design.md`

---

## File Map

### Backend — New Files
| File | Responsibility |
|------|---------------|
| `src/confluence_engine/engine/range_analyzer.py` | Range score computation: range %, Bollinger width, ATR %, mean reversion, days in range |
| `src/confluence_engine/engine/options_math.py` | Black-Scholes pricing, P&L curve generation, strike placement logic |
| `src/confluence_engine/models.py` | Add Range + Structure response models (extend existing) |
| `tests/test_range_analyzer.py` | Unit tests for range scoring |
| `tests/test_options_math.py` | Unit tests for options pricing and structure generation |
| `tests/test_range_api.py` | Integration tests for range endpoints |

### Backend — Modified Files
| File | Change |
|------|--------|
| `src/confluence_engine/api/routes.py` | Add `/api/range/{symbol}` and `/api/range/{symbol}/structure` endpoints |
| `src/confluence_engine/api/app.py` | Add override support to CORS origins for Railway domain |
| `src/confluence_engine/engine/pipeline.py` | Add `fetch_ohlcv()` public method so range analyzer can reuse cached data |

### Frontend — New Files
| File | Responsibility |
|------|---------------|
| `frontend/src/components/RangeChart.tsx` | Chart with shaded range band + gravity center line |
| `frontend/src/components/StructurePanel.tsx` | P&L diagram + structure details (legs, strikes, max profit/loss) |
| `frontend/src/components/TuningPanel.tsx` | Sliders for method weights, range lookback, DTE, wing width |
| `frontend/src/components/DisclaimerBanner.tsx` | "Not trading advice" persistent banner |
| `frontend/src/components/OverrideBadge.tsx` | Yellow badge showing active override count + reset button |
| `frontend/src/services/localStore.ts` | IndexedDB wrapper for override persistence |

### Frontend — Modified Files
| File | Change |
|------|--------|
| `frontend/src/App.tsx` | Add mode toggle, conditionally render Confluence vs Range views |
| `frontend/src/App.css` | Update grid layout for tuning panel (3-column on desktop) |
| `frontend/src/store.ts` | Add range state, overrides state, mode toggle, range API calls |
| `frontend/src/types.ts` | Add RangeAnalysis, StructureResult, Override types |
| `frontend/src/services/api.ts` | Add fetchRange(), fetchStructure() with override params |

---

## Task 1: Range Analyzer — Backend Core

**Files:**
- Create: `src/confluence_engine/engine/range_analyzer.py`
- Create: `tests/test_range_analyzer.py`

This is the brain of Range mode. It takes OHLCV data and returns a Range Score (0-100) plus boundary information.

- [ ] **Step 1: Write the failing test for range score computation**

```python
# tests/test_range_analyzer.py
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
    return pd.DataFrame({
        "open": closes + np.random.uniform(-0.5, 0.5, n),
        "high": closes + np.random.uniform(0.5, 2.0, n),
        "low": closes - np.random.uniform(0.5, 2.0, n),
        "close": closes,
        "volume": np.random.randint(50000, 200000, n),
    }, index=pd.date_range("2026-02-27", periods=n, freq="B"))


@pytest.fixture
def trending_ohlcv() -> pd.DataFrame:
    """30 days of strong uptrend — bad condor candidate."""
    n = 30
    closes = 100.0 + np.arange(n) * 2.0  # +$2/day steady climb
    return pd.DataFrame({
        "open": closes - 0.5,
        "high": closes + 1.5,
        "low": closes - 1.5,
        "close": closes,
        "volume": np.random.randint(50000, 200000, n),
    }, index=pd.date_range("2026-02-27", periods=n, freq="B"))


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
    # Shorter lookback should use fewer bars
    assert short.days_in_range <= 10
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/jryan/projects/personal/confluence-engine && uv run python -m pytest tests/test_range_analyzer.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'confluence_engine.engine.range_analyzer'`

- [ ] **Step 3: Implement range analyzer**

```python
# src/confluence_engine/engine/range_analyzer.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd
import pandas_ta as ta


@dataclass(frozen=True)
class RangeAnalysis:
    """Result of range-bound analysis on a single ticker."""

    range_score: float          # 0-100, higher = better income candidate
    range_pct: float            # (high - low) / avg_close * 100
    bollinger_width: float      # (upper - lower) / middle
    atr_pct: float              # ATR / close * 100
    mean_reversion: float       # 0-1, how often price returns to center
    days_in_range: int          # consecutive days inside the range
    range_high: float           # upper boundary
    range_low: float            # lower boundary
    gravity_center: float       # VWAP or SMA — the price it keeps returning to
    suggested_structure: Literal["iron_condor", "calendar", "butterfly"]


def analyze_range(df: pd.DataFrame, lookback: int = 30) -> RangeAnalysis:
    """Analyze how range-bound a ticker is over the lookback period.

    Args:
        df: Daily OHLCV DataFrame (must have open/high/low/close/volume columns).
        lookback: Number of trading days to analyze.

    Returns:
        RangeAnalysis with score, boundaries, and structure suggestion.
    """
    data = df.tail(lookback).copy()

    if len(data) < 5:
        raise ValueError(f"Need at least 5 bars, got {len(data)}")

    closes = data["close"]
    highs = data["high"]
    lows = data["low"]

    # --- Metrics ---

    range_high = float(highs.max())
    range_low = float(lows.min())
    avg_close = float(closes.mean())
    current_close = float(closes.iloc[-1])

    # 1. Range % — how wide is the channel relative to price
    range_pct = (range_high - range_low) / avg_close * 100 if avg_close > 0 else 0.0

    # 2. Bollinger Width — volatility compression
    if len(data) >= 20:
        bb = ta.bbands(closes, length=20, std=2.0)
        if bb is not None and not bb.empty:
            upper = bb.iloc[-1, 0]  # BBU
            middle = bb.iloc[-1, 1]  # BBM
            lower = bb.iloc[-1, 2]  # BBL
            bollinger_width = (upper - lower) / middle if middle > 0 else 0.0
        else:
            bollinger_width = range_pct / 100  # fallback
    else:
        bollinger_width = range_pct / 100

    # 3. ATR % — normalized daily movement
    if len(data) >= 14:
        atr = ta.atr(highs, lows, closes, length=14)
        current_atr = float(atr.iloc[-1]) if atr is not None and not atr.empty else 0.0
    else:
        current_atr = float((highs - lows).mean())
    atr_pct = current_atr / current_close * 100 if current_close > 0 else 0.0

    # 4. Mean Reversion Score — how often price returns to center after touching edges
    sma = closes.rolling(window=min(10, len(data))).mean()
    if len(sma.dropna()) >= 5:
        above_sma = closes > sma
        crossings = (above_sma != above_sma.shift(1)).sum()
        max_crossings = len(sma.dropna()) - 1
        mean_reversion = float(crossings / max_crossings) if max_crossings > 0 else 0.0
        mean_reversion = min(mean_reversion, 1.0)
    else:
        mean_reversion = 0.5

    # 5. Days in Range — consecutive days within the detected channel
    # Use 1 ATR buffer for "in range" definition
    buffer = current_atr * 0.5
    in_range = (closes >= range_low - buffer) & (closes <= range_high + buffer)
    days_in_range = 0
    for val in reversed(in_range.values):
        if val:
            days_in_range += 1
        else:
            break
    days_in_range = min(days_in_range, lookback)

    # Gravity center — simple SMA as a proxy (VWAP needs intraday)
    gravity_center = float(sma.iloc[-1]) if not sma.empty and pd.notna(sma.iloc[-1]) else avg_close

    # --- Scoring ---
    # Each component scores 0-20, total 0-100
    # Lower range = better, lower ATR = better, higher reversion = better,
    # more days = better, tighter Bollinger = better

    range_score_component = max(0, 20 - range_pct * 2)      # 10% range = 0, 0% = 20
    atr_score = max(0, 20 - atr_pct * 5)                    # 4% ATR = 0, 0% = 20
    reversion_score = mean_reversion * 20                     # 1.0 = 20, 0.0 = 0
    days_score = min(days_in_range / lookback, 1.0) * 20     # all days in range = 20
    bw_score = max(0, 20 - bollinger_width * 100)            # 0.20 width = 0, 0.0 = 20

    range_score = range_score_component + atr_score + reversion_score + days_score + bw_score
    range_score = max(0.0, min(100.0, range_score))

    # --- Structure Suggestion ---
    dist_to_center = abs(current_close - gravity_center) / current_atr if current_atr > 0 else 0
    suggested_structure = _suggest_structure(range_score, bollinger_width, atr_pct, dist_to_center)

    return RangeAnalysis(
        range_score=round(range_score, 1),
        range_pct=round(range_pct, 2),
        bollinger_width=round(bollinger_width, 4),
        atr_pct=round(atr_pct, 2),
        mean_reversion=round(mean_reversion, 3),
        days_in_range=days_in_range,
        range_high=round(range_high, 2),
        range_low=round(range_low, 2),
        gravity_center=round(gravity_center, 2),
        suggested_structure=suggested_structure,
    )


def _suggest_structure(
    score: float, bw: float, atr_pct: float, dist_to_center: float
) -> Literal["iron_condor", "calendar", "butterfly"]:
    """Pick the best options structure based on range characteristics."""
    if score >= 85 and bw < 0.03 and atr_pct < 1.5:
        return "butterfly"
    if dist_to_center < 0.5:
        return "calendar"
    return "iron_condor"
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/jryan/projects/personal/confluence-engine && uv run python -m pytest tests/test_range_analyzer.py -v`
Expected: All 6 tests PASS

- [ ] **Step 5: Commit**

```bash
git add src/confluence_engine/engine/range_analyzer.py tests/test_range_analyzer.py
git commit -m "feat: add range analyzer — range score, boundaries, structure suggestion

TDD: 6 tests covering sideways vs trending scoring, boundaries, and structure selection.

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Task 2: Options Math — Black-Scholes + P&L Curves

**Files:**
- Create: `src/confluence_engine/engine/options_math.py`
- Create: `tests/test_options_math.py`

This module computes estimated options premiums and payoff curves. Uses Black-Scholes with historical volatility as a proxy for implied vol. All outputs are labeled as estimates.

- [ ] **Step 1: Write failing tests for options math**

```python
# tests/test_options_math.py
import pytest

from confluence_engine.engine.options_math import (
    StructureResult,
    Leg,
    build_iron_condor,
    build_calendar,
    build_butterfly,
    compute_payoff_curve,
)


def test_build_iron_condor():
    result = build_iron_condor(
        current_price=360.0,
        range_high=378.0,
        range_low=345.0,
        atr=8.0,
        dte=30,
        annual_vol=0.35,
    )
    assert isinstance(result, StructureResult)
    assert result.structure == "iron_condor"
    assert len(result.legs) == 4
    assert result.net_credit > 0
    assert result.max_profit > 0
    assert result.max_loss > 0
    assert len(result.breakevens) == 2
    assert result.breakevens[0] < result.breakevens[1]


def test_iron_condor_strikes_respect_range():
    result = build_iron_condor(
        current_price=360.0,
        range_high=378.0,
        range_low=345.0,
        atr=8.0,
        dte=30,
        annual_vol=0.35,
    )
    short_put = next(l for l in result.legs if l.type == "short_put")
    short_call = next(l for l in result.legs if l.type == "short_call")
    # Short strikes should be inside or near the range
    assert short_put.strike >= 340
    assert short_call.strike <= 385


def test_build_calendar():
    result = build_calendar(
        current_price=362.0,
        gravity_center=362.0,
        atr=8.0,
        dte_near=14,
        dte_far=45,
        annual_vol=0.35,
    )
    assert result.structure == "calendar"
    assert len(result.legs) == 2
    assert result.net_debit > 0


def test_build_butterfly():
    result = build_butterfly(
        current_price=362.0,
        gravity_center=362.0,
        atr=8.0,
        dte=30,
        annual_vol=0.35,
    )
    assert result.structure == "butterfly"
    assert len(result.legs) == 4


def test_payoff_curve_shape():
    result = build_iron_condor(
        current_price=360.0,
        range_high=378.0,
        range_low=345.0,
        atr=8.0,
        dte=30,
        annual_vol=0.35,
    )
    curve = compute_payoff_curve(result)
    assert len(curve) >= 20
    # Curve should have max profit in the middle and losses at edges
    prices = [p for p, _ in curve]
    payoffs = [pnl for _, pnl in curve]
    mid_idx = len(curve) // 2
    assert payoffs[mid_idx] > payoffs[0]   # middle > left edge
    assert payoffs[mid_idx] > payoffs[-1]  # middle > right edge


def test_annual_vol_from_ohlcv():
    import numpy as np
    import pandas as pd
    from confluence_engine.engine.options_math import estimate_annual_vol

    closes = pd.Series(100.0 + np.random.uniform(-2, 2, 30))
    vol = estimate_annual_vol(closes)
    assert 0 < vol < 2.0  # sanity — annualized vol between 0 and 200%
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/jryan/projects/personal/confluence-engine && uv run python -m pytest tests/test_options_math.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement options math**

```python
# src/confluence_engine/engine/options_math.py
"""Black-Scholes options pricing and P&L curve generation.

IMPORTANT: All premiums are ESTIMATES derived from historical volatility.
They will differ from live market quotes. Label all outputs as "Est." in the UI.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Leg:
    type: Literal["long_put", "short_put", "long_call", "short_call"]
    strike: float
    premium: float  # positive = credit received, negative = debit paid
    dte: int


@dataclass(frozen=True)
class StructureResult:
    structure: Literal["iron_condor", "calendar", "butterfly"]
    legs: list[Leg]
    dte: int
    net_credit: float = 0.0   # iron condor, butterfly
    net_debit: float = 0.0    # calendar
    max_profit: float = 0.0
    max_loss: float = 0.0
    breakevens: list[float] = field(default_factory=list)
    payoff_curve: list[tuple[float, float]] = field(default_factory=list)


def estimate_annual_vol(closes: pd.Series) -> float:
    """Estimate annualized volatility from daily closing prices."""
    if len(closes) < 5:
        return 0.30  # default 30%
    log_returns = np.log(closes / closes.shift(1)).dropna()
    daily_vol = float(log_returns.std())
    return daily_vol * math.sqrt(252)


def _black_scholes_call(S: float, K: float, T: float, r: float, sigma: float) -> float:
    """Black-Scholes call option price."""
    if T <= 0 or sigma <= 0:
        return max(S - K, 0.0)
    d1 = (math.log(S / K) + (r + sigma**2 / 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    return S * _norm_cdf(d1) - K * math.exp(-r * T) * _norm_cdf(d2)


def _black_scholes_put(S: float, K: float, T: float, r: float, sigma: float) -> float:
    """Black-Scholes put option price."""
    if T <= 0 or sigma <= 0:
        return max(K - S, 0.0)
    d1 = (math.log(S / K) + (r + sigma**2 / 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    return K * math.exp(-r * T) * _norm_cdf(-d2) - S * _norm_cdf(-d1)


def _norm_cdf(x: float) -> float:
    """Standard normal CDF using math.erfc for accuracy."""
    return 0.5 * math.erfc(-x / math.sqrt(2))


def _round_strike(price: float, tick: float = 1.0) -> float:
    """Round to nearest option strike tick (usually $1 or $5)."""
    if price > 200:
        tick = 5.0
    elif price > 50:
        tick = 1.0
    else:
        tick = 0.5
    return round(price / tick) * tick


def build_iron_condor(
    current_price: float,
    range_high: float,
    range_low: float,
    atr: float,
    dte: int = 30,
    annual_vol: float = 0.30,
    wing_width_atr: float = 1.0,
    strike_offset_atr: float = 0.25,
    risk_free_rate: float = 0.05,
) -> StructureResult:
    """Build an iron condor from range boundaries.

    Short strikes just inside the range edges. Wings 1 ATR outside.
    """
    T = dte / 365.0

    # Short strikes: just inside the range
    short_put_strike = _round_strike(range_low + atr * strike_offset_atr)
    short_call_strike = _round_strike(range_high - atr * strike_offset_atr)

    # Long strikes: wings outside the range
    long_put_strike = _round_strike(short_put_strike - atr * wing_width_atr)
    long_call_strike = _round_strike(short_call_strike + atr * wing_width_atr)

    # Ensure proper ordering
    if short_put_strike <= long_put_strike:
        long_put_strike = short_put_strike - _round_strike(atr)
    if short_call_strike >= long_call_strike:
        long_call_strike = short_call_strike + _round_strike(atr)

    # Price each leg
    sp_prem = _black_scholes_put(current_price, short_put_strike, T, risk_free_rate, annual_vol)
    lp_prem = _black_scholes_put(current_price, long_put_strike, T, risk_free_rate, annual_vol)
    sc_prem = _black_scholes_call(current_price, short_call_strike, T, risk_free_rate, annual_vol)
    lc_prem = _black_scholes_call(current_price, long_call_strike, T, risk_free_rate, annual_vol)

    net_credit = (sp_prem - lp_prem) + (sc_prem - lc_prem)
    put_width = short_put_strike - long_put_strike
    call_width = long_call_strike - short_call_strike
    max_width = max(put_width, call_width)
    max_loss = (max_width - net_credit) * 100  # per contract
    max_profit = net_credit * 100

    lower_be = short_put_strike - net_credit
    upper_be = short_call_strike + net_credit

    legs = [
        Leg("long_put", long_put_strike, round(-lp_prem, 2), dte),
        Leg("short_put", short_put_strike, round(sp_prem, 2), dte),
        Leg("short_call", short_call_strike, round(sc_prem, 2), dte),
        Leg("long_call", long_call_strike, round(lc_prem, 2), dte),
    ]

    result = StructureResult(
        structure="iron_condor",
        legs=legs,
        dte=dte,
        net_credit=round(net_credit, 2),
        max_profit=round(max_profit, 2),
        max_loss=round(max_loss, 2),
        breakevens=[round(lower_be, 2), round(upper_be, 2)],
    )
    return StructureResult(
        **{**result.__dict__, "payoff_curve": compute_payoff_curve(result)}
    )


def build_calendar(
    current_price: float,
    gravity_center: float,
    atr: float,
    dte_near: int = 14,
    dte_far: int = 45,
    annual_vol: float = 0.30,
    risk_free_rate: float = 0.05,
) -> StructureResult:
    """Build a calendar spread at the gravity center."""
    strike = _round_strike(gravity_center)
    T_near = dte_near / 365.0
    T_far = dte_far / 365.0

    near_prem = _black_scholes_call(current_price, strike, T_near, risk_free_rate, annual_vol)
    far_prem = _black_scholes_call(current_price, strike, T_far, risk_free_rate, annual_vol)
    net_debit = far_prem - near_prem

    legs = [
        Leg("short_call", strike, round(near_prem, 2), dte_near),
        Leg("long_call", strike, round(-far_prem, 2), dte_far),
    ]

    return StructureResult(
        structure="calendar",
        legs=legs,
        dte=dte_near,
        net_debit=round(net_debit, 2),
        max_profit=round(near_prem * 100, 2),  # approximate
        max_loss=round(net_debit * 100, 2),
        breakevens=[round(strike - net_debit, 2), round(strike + net_debit, 2)],
    )


def build_butterfly(
    current_price: float,
    gravity_center: float,
    atr: float,
    dte: int = 30,
    annual_vol: float = 0.30,
    risk_free_rate: float = 0.05,
) -> StructureResult:
    """Build an iron butterfly at the gravity center."""
    center = _round_strike(gravity_center)
    wing = _round_strike(atr * 1.5)
    T = dte / 365.0

    # Short straddle at center
    sp_prem = _black_scholes_put(current_price, center, T, risk_free_rate, annual_vol)
    sc_prem = _black_scholes_call(current_price, center, T, risk_free_rate, annual_vol)
    # Long wings
    lp_prem = _black_scholes_put(current_price, center - wing, T, risk_free_rate, annual_vol)
    lc_prem = _black_scholes_call(current_price, center + wing, T, risk_free_rate, annual_vol)

    net_credit = (sp_prem + sc_prem) - (lp_prem + lc_prem)

    legs = [
        Leg("long_put", center - wing, round(-lp_prem, 2), dte),
        Leg("short_put", center, round(sp_prem, 2), dte),
        Leg("short_call", center, round(sc_prem, 2), dte),
        Leg("long_call", center + wing, round(lc_prem, 2), dte),
    ]

    return StructureResult(
        structure="butterfly",
        legs=legs,
        dte=dte,
        net_credit=round(net_credit, 2),
        max_profit=round(net_credit * 100, 2),
        max_loss=round((wing - net_credit) * 100, 2),
        breakevens=[round(center - net_credit, 2), round(center + net_credit, 2)],
    )


def compute_payoff_curve(result: StructureResult, n_points: int = 50) -> list[tuple[float, float]]:
    """Compute payoff at expiration across a range of prices."""
    strikes = [l.strike for l in result.legs]
    low = min(strikes) - (max(strikes) - min(strikes)) * 0.3
    high = max(strikes) + (max(strikes) - min(strikes)) * 0.3
    prices = np.linspace(low, high, n_points)

    curve = []
    for price in prices:
        pnl = 0.0
        for leg in result.legs:
            if "call" in leg.type:
                intrinsic = max(price - leg.strike, 0)
            else:
                intrinsic = max(leg.strike - price, 0)

            if leg.type.startswith("short"):
                pnl += (leg.premium - intrinsic) * 100
            else:
                pnl += (intrinsic + leg.premium) * 100  # premium is negative for longs

        curve.append((round(float(price), 2), round(pnl, 2)))

    return curve
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /home/jryan/projects/personal/confluence-engine && uv run python -m pytest tests/test_options_math.py -v`
Expected: All 6 tests PASS

- [ ] **Step 5: Commit**

```bash
git add src/confluence_engine/engine/options_math.py tests/test_options_math.py
git commit -m "feat: add options math — Black-Scholes pricing, iron condor/calendar/butterfly

TDD: 6 tests covering structure generation, strike placement, payoff curves, and vol estimation.
All premiums are estimates from historical vol — labeled accordingly.

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Task 3: Range API Models + Endpoints

**Files:**
- Modify: `src/confluence_engine/models.py`
- Modify: `src/confluence_engine/api/routes.py`
- Modify: `src/confluence_engine/engine/pipeline.py`
- Create: `tests/test_range_api.py`

Wire up the range analyzer and options math to the REST API.

- [ ] **Step 1: Add Range + Structure response models**

Add to the end of `src/confluence_engine/models.py`, before the `RegimeConfig` section:

```python
# --- Range Analysis Response Models ---


class RangeResponse(BaseModel):
    symbol: str
    range_score: float
    range_pct: float
    bollinger_width: float
    atr_pct: float
    mean_reversion: float
    days_in_range: int
    range_high: float
    range_low: float
    gravity_center: float
    suggested_structure: str
    regime: str | None = None


class LegResponse(BaseModel):
    type: str
    strike: float
    premium: float
    dte: int


class StructureResponse(BaseModel):
    structure: str
    legs: list[LegResponse]
    dte: int
    net_credit: float = 0.0
    net_debit: float = 0.0
    max_profit: float = 0.0
    max_loss: float = 0.0
    breakevens: list[float] = []
    payoff_curve: list[list[float]] = []
```

- [ ] **Step 2: Add `fetch_ohlcv` to Pipeline for shared data access**

Add this method to the `Pipeline` class in `src/confluence_engine/engine/pipeline.py`, after `recompute_with_age`:

```python
    def fetch_ohlcv(self, symbol: str, force: bool = False) -> dict[str, pd.DataFrame]:
        """Fetch OHLCV data for a symbol — used by range analyzer to reuse cached data."""
        all_timeframes = set()
        for method in self.registry.get_enabled_methods():
            config = self._methods_config.get(method.name, {})
            for tf_name in config.get("timeframes", ["daily"]):
                all_timeframes.add(tf_name)
        return self.fetcher.fetch(symbol, list(all_timeframes), force=force)
```

- [ ] **Step 3: Add range endpoints to routes.py**

Add these endpoints inside the `create_router()` function in `src/confluence_engine/api/routes.py`, before the `return router` line.

Add to imports at top of file:
```python
import json as json_module

from confluence_engine.engine.range_analyzer import analyze_range
from confluence_engine.engine.options_math import (
    build_iron_condor,
    build_calendar,
    build_butterfly,
    estimate_annual_vol,
)
from confluence_engine.models import (
    LegResponse,
    RangeResponse,
    StructureResponse,
)
```

Add endpoints:
```python
    @router.get("/range/{symbol}", response_model=RangeResponse)
    def get_range(symbol: str, request: Request, lookback: int = 30) -> RangeResponse:
        pipeline = request.app.state.pipeline
        try:
            ohlcv = pipeline.fetch_ohlcv(symbol)
        except (ConnectionError, TimeoutError) as e:
            logger.error("Upstream data fetch failed for %s: %s", symbol, e)
            raise HTTPException(status_code=502, detail="Upstream data source unavailable")

        daily = ohlcv.get("daily")
        if daily is None or daily.empty:
            raise HTTPException(status_code=400, detail=f"No daily data for {symbol}")

        try:
            analysis = analyze_range(daily, lookback=lookback)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        # Detect regime for context
        regime_name = None
        try:
            result = pipeline.compute_zones_with_age(symbol)
            if result.regime is not None:
                regime_name = result.regime.regime
        except Exception:
            pass

        return RangeResponse(
            symbol=symbol,
            range_score=analysis.range_score,
            range_pct=analysis.range_pct,
            bollinger_width=analysis.bollinger_width,
            atr_pct=analysis.atr_pct,
            mean_reversion=analysis.mean_reversion,
            days_in_range=analysis.days_in_range,
            range_high=analysis.range_high,
            range_low=analysis.range_low,
            gravity_center=analysis.gravity_center,
            suggested_structure=analysis.suggested_structure,
            regime=regime_name,
        )

    @router.get("/range/{symbol}/structure", response_model=StructureResponse)
    def get_structure(
        symbol: str,
        request: Request,
        type: str = "iron_condor",
        lookback: int = 30,
        dte: int = 30,
        wing_width_atr: float = 1.0,
        strike_offset_atr: float = 0.25,
        overrides: str | None = None,
    ) -> StructureResponse:
        pipeline = request.app.state.pipeline
        try:
            ohlcv = pipeline.fetch_ohlcv(symbol)
        except (ConnectionError, TimeoutError) as e:
            logger.error("Upstream data fetch failed for %s: %s", symbol, e)
            raise HTTPException(status_code=502, detail="Upstream data source unavailable")

        daily = ohlcv.get("daily")
        if daily is None or daily.empty:
            raise HTTPException(status_code=400, detail=f"No daily data for {symbol}")

        try:
            analysis = analyze_range(daily, lookback=lookback)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        closes = daily["close"]
        current_price = float(closes.iloc[-1])
        annual_vol = estimate_annual_vol(closes)
        atr_val = float((daily["high"] - daily["low"]).tail(14).mean())

        # Parse overrides for strike adjustments
        override_dict = {}
        if overrides:
            try:
                override_dict = json_module.loads(overrides)
            except json_module.JSONDecodeError:
                pass

        if type == "iron_condor":
            result = build_iron_condor(
                current_price=current_price,
                range_high=override_dict.get("range_high", analysis.range_high),
                range_low=override_dict.get("range_low", analysis.range_low),
                atr=atr_val,
                dte=dte,
                annual_vol=annual_vol,
                wing_width_atr=wing_width_atr,
                strike_offset_atr=strike_offset_atr,
            )
        elif type == "calendar":
            result = build_calendar(
                current_price=current_price,
                gravity_center=override_dict.get("gravity_center", analysis.gravity_center),
                atr=atr_val,
                dte_near=dte,
                dte_far=dte * 2,
                annual_vol=annual_vol,
            )
        elif type == "butterfly":
            result = build_butterfly(
                current_price=current_price,
                gravity_center=override_dict.get("gravity_center", analysis.gravity_center),
                atr=atr_val,
                dte=dte,
                annual_vol=annual_vol,
            )
        else:
            raise HTTPException(status_code=400, detail=f"Unknown structure type: {type}")

        return StructureResponse(
            structure=result.structure,
            legs=[LegResponse(type=l.type, strike=l.strike, premium=l.premium, dte=l.dte) for l in result.legs],
            dte=result.dte,
            net_credit=result.net_credit,
            net_debit=result.net_debit,
            max_profit=result.max_profit,
            max_loss=result.max_loss,
            breakevens=result.breakevens,
            payoff_curve=[[p, pnl] for p, pnl in result.payoff_curve],
        )
```

- [ ] **Step 4: Write API integration tests**

```python
# tests/test_range_api.py
import pytest
from httpx import ASGITransport, AsyncClient

from confluence_engine.api.app import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.live
async def test_range_endpoint(client):
    resp = await client.get("/api/range/TSLA")
    assert resp.status_code == 200
    data = resp.json()
    assert "range_score" in data
    assert "suggested_structure" in data
    assert data["range_high"] > data["range_low"]


@pytest.mark.live
async def test_structure_endpoint(client):
    resp = await client.get("/api/range/TSLA/structure?type=iron_condor&dte=30")
    assert resp.status_code == 200
    data = resp.json()
    assert data["structure"] == "iron_condor"
    assert len(data["legs"]) == 4
    assert len(data["payoff_curve"]) > 0


@pytest.mark.live
async def test_structure_with_overrides(client):
    resp = await client.get('/api/range/TSLA/structure?type=iron_condor&dte=30&overrides={"range_high":400}')
    assert resp.status_code == 200


@pytest.mark.live
async def test_invalid_structure_type(client):
    resp = await client.get("/api/range/TSLA/structure?type=straddle")
    assert resp.status_code == 400
```

- [ ] **Step 5: Run all tests**

Run: `cd /home/jryan/projects/personal/confluence-engine && uv run python -m pytest tests/test_range_analyzer.py tests/test_options_math.py -v -m "not live"`
Expected: All unit tests PASS (API tests are `@pytest.mark.live` so they're skipped)

- [ ] **Step 6: Commit**

```bash
git add src/confluence_engine/models.py src/confluence_engine/api/routes.py src/confluence_engine/engine/pipeline.py tests/test_range_api.py
git commit -m "feat: add range API endpoints — /api/range/{symbol} and /api/range/{symbol}/structure

Range analysis returns score, boundaries, and structure suggestion.
Structure endpoint returns legs, strikes, P&L curve with override support.

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Task 4: Frontend Types + API Client

**Files:**
- Modify: `frontend/src/types.ts`
- Modify: `frontend/src/services/api.ts`

Add the TypeScript types and API functions for Range mode.

- [ ] **Step 1: Add Range types to types.ts**

Append to `frontend/src/types.ts`:

```typescript
export interface RangeAnalysis {
  symbol: string
  range_score: number
  range_pct: number
  bollinger_width: number
  atr_pct: number
  mean_reversion: number
  days_in_range: number
  range_high: number
  range_low: number
  gravity_center: number
  suggested_structure: string
  regime: string | null
}

export interface StructureLeg {
  type: string
  strike: number
  premium: number
  dte: number
}

export interface StructureResult {
  structure: string
  legs: StructureLeg[]
  dte: number
  net_credit: number
  net_debit: number
  max_profit: number
  max_loss: number
  breakevens: number[]
  payoff_curve: [number, number][]
}

export type EngineMode = 'confluence' | 'range'

export interface Overrides {
  [key: string]: number | string | boolean
}
```

- [ ] **Step 2: Add Range API functions to api.ts**

Append to `frontend/src/services/api.ts`:

```typescript
export async function fetchRange(
  symbol: string,
  lookback: number = 30,
): Promise<RangeAnalysis> {
  const params = new URLSearchParams({ lookback: String(lookback) })
  const res = await fetch(`${BASE}/range/${encodeURIComponent(symbol)}?${params}`)
  if (!res.ok) throw new Error(`Failed to fetch range: ${res.statusText}`)
  return res.json()
}

export async function fetchStructure(
  symbol: string,
  type: string = 'iron_condor',
  dte: number = 30,
  wingWidthAtr: number = 1.0,
  strikeOffsetAtr: number = 0.25,
  overrides?: Record<string, number>,
): Promise<StructureResult> {
  const params = new URLSearchParams({
    type,
    dte: String(dte),
    wing_width_atr: String(wingWidthAtr),
    strike_offset_atr: String(strikeOffsetAtr),
  })
  if (overrides) {
    params.set('overrides', JSON.stringify(overrides))
  }
  const res = await fetch(`${BASE}/range/${encodeURIComponent(symbol)}/structure?${params}`)
  if (!res.ok) throw new Error(`Failed to fetch structure: ${res.statusText}`)
  return res.json()
}
```

Add to the import line at top of api.ts:
```typescript
import type { ZonesResponse, MethodInfo, OHLCVBar, SymbolInfo, RangeAnalysis, StructureResult } from '../types'
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/types.ts frontend/src/services/api.ts
git commit -m "feat: add Range mode types and API client functions

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Task 5: Zustand Store — Mode Toggle + Range State + Overrides

**Files:**
- Modify: `frontend/src/store.ts`
- Create: `frontend/src/services/localStore.ts`

Add mode switching, range analysis state, override management, and IndexedDB persistence.

- [ ] **Step 1: Create IndexedDB wrapper for override persistence**

```typescript
// frontend/src/services/localStore.ts
const DB_NAME = 'confluence-engine'
const DB_VERSION = 1
const STORE_NAME = 'overrides'

function openDB(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION)
    request.onupgradeneeded = () => {
      request.result.createObjectStore(STORE_NAME)
    }
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
}

export async function loadOverrides(): Promise<Record<string, number>> {
  try {
    const db = await openDB()
    return new Promise((resolve) => {
      const tx = db.transaction(STORE_NAME, 'readonly')
      const store = tx.objectStore(STORE_NAME)
      const request = store.get('current')
      request.onsuccess = () => resolve(request.result ?? {})
      request.onerror = () => resolve({})
    })
  } catch {
    return {}
  }
}

export async function saveOverrides(overrides: Record<string, number>): Promise<void> {
  try {
    const db = await openDB()
    const tx = db.transaction(STORE_NAME, 'readwrite')
    tx.objectStore(STORE_NAME).put(overrides, 'current')
  } catch {
    // Silent fail — overrides will reset on refresh
  }
}
```

- [ ] **Step 2: Extend the Zustand store**

Replace the contents of `frontend/src/store.ts` with:

```typescript
import { create } from 'zustand'
import type {
  ScoredZone, MethodInfo, OHLCVBar, DataAge, SymbolInfo,
  RangeAnalysis, StructureResult, EngineMode, Overrides,
} from './types'
import {
  fetchZones, fetchMethods, recompute as apiRecompute,
  fetchOHLCV, fetchSymbols, fetchRange, fetchStructure,
} from './services/api'
import { loadOverrides, saveOverrides } from './services/localStore'

type RefreshInterval = 60 | 300 | 900 | 1800

interface EngineStore {
  // Shared
  symbol: string
  symbols: SymbolInfo[]
  mode: EngineMode
  ohlcv: OHLCVBar[]
  loading: boolean
  error: string | null

  // Confluence
  zones: ScoredZone[]
  methods: MethodInfo[]
  computedAt: string | null
  dataAge: DataAge[]
  regime: string | null

  // Range
  rangeAnalysis: RangeAnalysis | null
  structure: StructureResult | null
  rangeLookback: number
  rangeDte: number
  rangeWingWidth: number
  rangeStrikeOffset: number
  rangeStructureType: string

  // Overrides
  overrides: Overrides

  // Auto-refresh
  autoRefresh: boolean
  refreshInterval: RefreshInterval
  secondsUntilRefresh: number
  _refreshTimer: ReturnType<typeof setInterval> | null
  _countdownTimer: ReturnType<typeof setInterval> | null

  // Actions
  setSymbol: (symbol: string) => void
  setMode: (mode: EngineMode) => void
  loadSymbols: () => Promise<void>
  loadZones: () => Promise<void>
  loadMethods: () => Promise<void>
  loadOHLCV: () => Promise<void>
  recompute: () => Promise<void>
  loadRange: () => Promise<void>
  loadStructure: () => Promise<void>
  setRangeLookback: (days: number) => void
  setRangeDte: (dte: number) => void
  setRangeWingWidth: (width: number) => void
  setRangeStrikeOffset: (offset: number) => void
  setRangeStructureType: (type: string) => void
  setOverride: (key: string, value: number) => void
  resetOverrides: () => void
  initOverrides: () => Promise<void>
  setAutoRefresh: (enabled: boolean) => void
  setRefreshInterval: (interval: RefreshInterval) => void
}

export const useEngineStore = create<EngineStore>((set, get) => ({
  symbol: 'ES=F',
  symbols: [],
  mode: 'confluence',
  ohlcv: [],
  loading: false,
  error: null,

  zones: [],
  methods: [],
  computedAt: null,
  dataAge: [],
  regime: null,

  rangeAnalysis: null,
  structure: null,
  rangeLookback: 30,
  rangeDte: 30,
  rangeWingWidth: 1.0,
  rangeStrikeOffset: 0.25,
  rangeStructureType: 'auto',

  overrides: {},

  autoRefresh: false,
  refreshInterval: 300,
  secondsUntilRefresh: 0,
  _refreshTimer: null,
  _countdownTimer: null,

  setSymbol: (symbol) => {
    set({ symbol })
    const { mode } = get()
    get().loadOHLCV()
    if (mode === 'confluence') get().loadZones()
    else { get().loadRange(); get().loadStructure() }
  },

  setMode: (mode) => {
    set({ mode })
    if (mode === 'confluence') get().loadZones()
    else { get().loadRange(); get().loadStructure() }
  },

  loadSymbols: async () => {
    try {
      const data = await fetchSymbols()
      set({ symbols: data })
    } catch (e) {
      set({ error: (e as Error).message })
    }
  },

  loadZones: async () => {
    set({ loading: true, error: null })
    try {
      const data = await fetchZones(get().symbol)
      set({
        zones: data.zones,
        computedAt: data.meta.computed_at,
        dataAge: data.meta.data_age ?? [],
        regime: data.meta.regime ?? null,
        loading: false,
      })
    } catch (e) {
      set({ error: (e as Error).message, loading: false })
    }
  },

  loadMethods: async () => {
    try {
      const data = await fetchMethods()
      set({ methods: data.methods })
    } catch (e) {
      set({ error: (e as Error).message })
    }
  },

  loadOHLCV: async () => {
    try {
      const data = await fetchOHLCV(get().symbol)
      set({ ohlcv: data })
    } catch (e) {
      set({ error: (e as Error).message })
    }
  },

  recompute: async () => {
    set({ loading: true, error: null })
    try {
      const data = await apiRecompute(get().symbol)
      set({
        zones: data.zones,
        computedAt: data.meta.computed_at,
        dataAge: data.meta.data_age ?? [],
        regime: data.meta.regime ?? null,
        loading: false,
      })
      get().loadOHLCV()
    } catch (e) {
      set({ error: (e as Error).message, loading: false })
    }
  },

  loadRange: async () => {
    set({ loading: true, error: null })
    try {
      const { symbol, rangeLookback } = get()
      const data = await fetchRange(symbol, rangeLookback)
      set({ rangeAnalysis: data, regime: data.regime, loading: false })
    } catch (e) {
      set({ error: (e as Error).message, loading: false })
    }
  },

  loadStructure: async () => {
    const { symbol, rangeAnalysis, rangeDte, rangeWingWidth, rangeStrikeOffset, rangeStructureType } = get()
    if (!rangeAnalysis) return
    try {
      const type = rangeStructureType === 'auto' ? rangeAnalysis.suggested_structure : rangeStructureType
      const data = await fetchStructure(symbol, type, rangeDte, rangeWingWidth, rangeStrikeOffset)
      set({ structure: data })
    } catch (e) {
      set({ error: (e as Error).message })
    }
  },

  setRangeLookback: (days) => {
    set({ rangeLookback: days })
    get().loadRange().then(() => get().loadStructure())
  },
  setRangeDte: (dte) => {
    set({ rangeDte: dte })
    get().loadStructure()
  },
  setRangeWingWidth: (width) => {
    set({ rangeWingWidth: width })
    get().loadStructure()
  },
  setRangeStrikeOffset: (offset) => {
    set({ rangeStrikeOffset: offset })
    get().loadStructure()
  },
  setRangeStructureType: (type) => {
    set({ rangeStructureType: type })
    get().loadStructure()
  },

  setOverride: (key, value) => {
    const overrides = { ...get().overrides, [key]: value }
    set({ overrides })
    saveOverrides(overrides as Record<string, number>)
  },
  resetOverrides: () => {
    set({ overrides: {} })
    saveOverrides({})
  },
  initOverrides: async () => {
    const saved = await loadOverrides()
    if (Object.keys(saved).length > 0) {
      set({ overrides: saved })
    }
  },

  setAutoRefresh: (enabled) => {
    const state = get()
    if (state._refreshTimer) clearInterval(state._refreshTimer)
    if (state._countdownTimer) clearInterval(state._countdownTimer)

    if (!enabled) {
      set({ autoRefresh: false, secondsUntilRefresh: 0, _refreshTimer: null, _countdownTimer: null })
      return
    }

    const interval = state.refreshInterval
    set({ autoRefresh: true, secondsUntilRefresh: interval })

    const refreshTimer = setInterval(() => {
      const s = get()
      if (!s.loading) {
        if (s.mode === 'confluence') s.recompute()
        else { s.loadRange(); s.loadStructure() }
        set({ secondsUntilRefresh: s.refreshInterval })
      }
    }, interval * 1000)

    const countdownTimer = setInterval(() => {
      set((prev) => ({ secondsUntilRefresh: Math.max(0, prev.secondsUntilRefresh - 1) }))
    }, 1000)

    set({ _refreshTimer: refreshTimer, _countdownTimer: countdownTimer })
  },

  setRefreshInterval: (interval) => {
    set({ refreshInterval: interval })
    if (get().autoRefresh) get().setAutoRefresh(true)
  },
}))
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/store.ts frontend/src/services/localStore.ts
git commit -m "feat: add Range mode state, override management, IndexedDB persistence

Zustand store extended with range analysis, structure state, override tracking.
Mode toggle switches between Confluence and Range data flows.
Overrides persist to IndexedDB across browser sessions.

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Task 6: Frontend Components — Disclaimer, Override Badge, Tuning Panel

**Files:**
- Create: `frontend/src/components/DisclaimerBanner.tsx`
- Create: `frontend/src/components/OverrideBadge.tsx`
- Create: `frontend/src/components/TuningPanel.tsx`

- [ ] **Step 1: Create DisclaimerBanner**

```tsx
// frontend/src/components/DisclaimerBanner.tsx
export function DisclaimerBanner() {
  return (
    <div style={{
      padding: '6px 24px',
      backgroundColor: 'var(--bg-tertiary)',
      borderBottom: '1px solid var(--border)',
      fontSize: '0.75rem',
      color: 'var(--text-dim)',
      display: 'flex',
      alignItems: 'center',
      gap: '6px',
    }}>
      <span style={{ fontSize: '0.875rem' }}>&#9888;</span>
      Not trading advice — estimated data, verify with your broker before executing
    </div>
  )
}
```

- [ ] **Step 2: Create OverrideBadge**

```tsx
// frontend/src/components/OverrideBadge.tsx
import { useEngineStore } from '../store'

export function OverrideBadge() {
  const { overrides, resetOverrides } = useEngineStore()
  const count = Object.keys(overrides).length

  if (count === 0) return null

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
      <span style={{
        padding: '2px 8px',
        borderRadius: '4px',
        fontSize: '0.75rem',
        fontWeight: 600,
        backgroundColor: '#eab308',
        color: '#000',
      }}>
        {count} override{count > 1 ? 's' : ''}
      </span>
      <button
        onClick={resetOverrides}
        style={{
          padding: '2px 8px',
          borderRadius: '4px',
          border: 'none',
          fontSize: '0.7rem',
          cursor: 'pointer',
          backgroundColor: 'var(--bg-tertiary)',
          color: 'var(--text-dim)',
        }}
      >
        Reset
      </button>
    </div>
  )
}
```

- [ ] **Step 3: Create TuningPanel**

```tsx
// frontend/src/components/TuningPanel.tsx
import { useEngineStore } from '../store'
import { OverrideBadge } from './OverrideBadge'

function Slider({ label, value, min, max, step, onChange }: {
  label: string; value: number; min: number; max: number; step: number;
  onChange: (v: number) => void;
}) {
  return (
    <div style={{ padding: '4px 0' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8125rem' }}>
        <span style={{ color: 'var(--text-secondary)' }}>{label}</span>
        <span style={{ fontFamily: 'monospace', color: 'var(--text-primary)' }}>{value}</span>
      </div>
      <input
        type="range" min={min} max={max} step={step} value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        style={{ width: '100%', accentColor: 'var(--accent)' }}
      />
    </div>
  )
}

export function TuningPanel() {
  const {
    mode, methods,
    rangeLookback, setRangeLookback,
    rangeDte, setRangeDte,
    rangeWingWidth, setRangeWingWidth,
    rangeStrikeOffset, setRangeStrikeOffset,
    rangeStructureType, setRangeStructureType,
    overrides, setOverride,
  } = useEngineStore()

  return (
    <div style={{ padding: '16px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
        <h2 style={{
          fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-secondary)',
          textTransform: 'uppercase', letterSpacing: '0.05em', margin: 0,
        }}>
          Tuning
        </h2>
        <OverrideBadge />
      </div>

      {mode === 'confluence' && (
        <>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)', marginBottom: '8px', textTransform: 'uppercase' }}>
            Method Weights
          </div>
          {methods.map((m) => (
            <Slider
              key={m.name}
              label={m.name.replace(/_/g, ' ')}
              value={(overrides[m.name] as number) ?? m.weight}
              min={0} max={2} step={0.1}
              onChange={(v) => setOverride(m.name, v)}
            />
          ))}
        </>
      )}

      {mode === 'range' && (
        <>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)', marginBottom: '8px', textTransform: 'uppercase' }}>
            Range Settings
          </div>
          <Slider label="Lookback (days)" value={rangeLookback} min={14} max={120} step={1} onChange={setRangeLookback} />
          <Slider label="DTE" value={rangeDte} min={7} max={90} step={1} onChange={setRangeDte} />
          <Slider label="Wing Width (ATR)" value={rangeWingWidth} min={0.5} max={3} step={0.1} onChange={setRangeWingWidth} />
          <Slider label="Strike Offset (ATR)" value={rangeStrikeOffset} min={0} max={2} step={0.05} onChange={setRangeStrikeOffset} />

          <div style={{ marginTop: '12px' }}>
            <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', marginBottom: '4px' }}>Structure</div>
            {['auto', 'iron_condor', 'calendar', 'butterfly'].map((t) => (
              <button
                key={t}
                onClick={() => setRangeStructureType(t)}
                style={{
                  padding: '4px 10px', marginRight: '4px', marginBottom: '4px',
                  borderRadius: '4px', border: 'none', fontSize: '0.75rem',
                  cursor: 'pointer',
                  backgroundColor: rangeStructureType === t ? 'var(--accent)' : 'var(--bg-tertiary)',
                  color: rangeStructureType === t ? '#fff' : 'var(--text-secondary)',
                }}
              >
                {t === 'auto' ? 'Auto' : t.replace(/_/g, ' ')}
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  )
}
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/components/DisclaimerBanner.tsx frontend/src/components/OverrideBadge.tsx frontend/src/components/TuningPanel.tsx
git commit -m "feat: add DisclaimerBanner, OverrideBadge, and TuningPanel components

Disclaimer banner shown persistently. Override badge shows active count with reset.
TuningPanel renders mode-specific sliders for Confluence weights and Range parameters.

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Task 7: Frontend Components — Range Chart + Structure Panel

**Files:**
- Create: `frontend/src/components/RangeChart.tsx`
- Create: `frontend/src/components/StructurePanel.tsx`

- [ ] **Step 1: Create RangeChart with shaded range band**

```tsx
// frontend/src/components/RangeChart.tsx
import { useEffect, useRef } from 'react'
import { createChart, CandlestickSeries, LineSeries } from 'lightweight-charts'
import { useEngineStore } from '../store'

function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

export function RangeChart() {
  const chartContainerRef = useRef<HTMLDivElement>(null)
  const { ohlcv, rangeAnalysis, symbol } = useEngineStore()

  useEffect(() => {
    if (!chartContainerRef.current) return

    const bgPrimary = cssVar('--bg-primary') || '#0a0c0f'
    const textSecondary = cssVar('--text-secondary') || '#94a3b8'
    const borderColor = cssVar('--border') || '#1e293b'

    const chart = createChart(chartContainerRef.current, {
      layout: { background: { color: bgPrimary }, textColor: textSecondary },
      grid: { vertLines: { color: borderColor }, horzLines: { color: borderColor } },
      rightPriceScale: { borderColor },
      timeScale: { borderColor },
      width: chartContainerRef.current.clientWidth,
      height: 400,
      crosshair: { mode: 0 },
    })

    if (ohlcv.length > 0) {
      const candleSeries = chart.addSeries(CandlestickSeries, {
        upColor: '#22c55e', downColor: '#ef4444',
        borderUpColor: '#22c55e', borderDownColor: '#ef4444',
        wickUpColor: '#22c55e', wickDownColor: '#ef4444',
      })
      candleSeries.setData(ohlcv)

      if (rangeAnalysis) {
        // Range high — red dashed
        candleSeries.createPriceLine({
          price: rangeAnalysis.range_high,
          color: '#ef4444',
          lineWidth: 2,
          lineStyle: 2,
          axisLabelVisible: true,
          title: `R ${rangeAnalysis.range_high.toFixed(2)}`,
        })

        // Range low — green dashed
        candleSeries.createPriceLine({
          price: rangeAnalysis.range_low,
          color: '#22c55e',
          lineWidth: 2,
          lineStyle: 2,
          axisLabelVisible: true,
          title: `S ${rangeAnalysis.range_low.toFixed(2)}`,
        })

        // Gravity center — blue solid
        candleSeries.createPriceLine({
          price: rangeAnalysis.gravity_center,
          color: '#3b82f6',
          lineWidth: 1,
          lineStyle: 0,
          axisLabelVisible: true,
          title: 'Center',
        })
      }
    }

    chart.timeScale().fitContent()

    const handleResize = () => {
      if (chartContainerRef.current) {
        chart.applyOptions({ width: chartContainerRef.current.clientWidth })
      }
    }
    window.addEventListener('resize', handleResize)
    return () => { window.removeEventListener('resize', handleResize); chart.remove() }
  }, [ohlcv, rangeAnalysis, symbol])

  return (
    <div style={{ padding: '16px' }}>
      {rangeAnalysis && (
        <div style={{
          display: 'flex', gap: '16px', marginBottom: '12px', flexWrap: 'wrap',
          fontSize: '0.8125rem',
        }}>
          <Stat label="Range Score" value={String(rangeAnalysis.range_score)} color={
            rangeAnalysis.range_score >= 70 ? '#22c55e' : rangeAnalysis.range_score >= 40 ? '#eab308' : '#ef4444'
          } />
          <Stat label="Range" value={`${rangeAnalysis.range_pct}%`} />
          <Stat label="ATR" value={`${rangeAnalysis.atr_pct}%`} />
          <Stat label="Reversion" value={`${(rangeAnalysis.mean_reversion * 100).toFixed(0)}%`} />
          <Stat label="Days" value={String(rangeAnalysis.days_in_range)} />
          <Stat label="Structure" value={rangeAnalysis.suggested_structure.replace(/_/g, ' ')} />
        </div>
      )}
      <div ref={chartContainerRef} style={{ borderRadius: '8px', overflow: 'hidden' }} />
      {!rangeAnalysis && ohlcv.length === 0 && (
        <div style={{ textAlign: 'center', padding: '48px', color: 'var(--text-dim)' }}>Loading data...</div>
      )}
    </div>
  )
}

function Stat({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div>
      <div style={{ color: 'var(--text-dim)', fontSize: '0.7rem', textTransform: 'uppercase' }}>{label}</div>
      <div style={{ color: color ?? 'var(--text-primary)', fontWeight: 600, fontFamily: 'monospace' }}>{value}</div>
    </div>
  )
}
```

- [ ] **Step 2: Create StructurePanel with P&L diagram**

```tsx
// frontend/src/components/StructurePanel.tsx
import { useRef, useEffect } from 'react'
import { useEngineStore } from '../store'

export function StructurePanel() {
  const { structure, loading } = useEngineStore()
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    if (!canvasRef.current || !structure || structure.payoff_curve.length === 0) return

    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    const dpr = window.devicePixelRatio || 1
    const w = canvas.clientWidth
    const h = canvas.clientHeight
    canvas.width = w * dpr
    canvas.height = h * dpr
    ctx.scale(dpr, dpr)

    const curve = structure.payoff_curve
    const prices = curve.map(([p]) => p)
    const pnls = curve.map(([, pnl]) => pnl)
    const minP = Math.min(...prices)
    const maxP = Math.max(...prices)
    const minPnl = Math.min(...pnls)
    const maxPnl = Math.max(...pnls)

    const pad = { top: 20, right: 16, bottom: 30, left: 56 }
    const plotW = w - pad.left - pad.right
    const plotH = h - pad.top - pad.bottom

    const xScale = (p: number) => pad.left + ((p - minP) / (maxP - minP)) * plotW
    const yScale = (pnl: number) => pad.top + plotH - ((pnl - minPnl) / (maxPnl - minPnl || 1)) * plotH

    // Background
    ctx.fillStyle = getComputedStyle(document.documentElement).getPropertyValue('--bg-primary').trim() || '#0a0c0f'
    ctx.fillRect(0, 0, w, h)

    // Zero line
    if (minPnl < 0 && maxPnl > 0) {
      const zeroY = yScale(0)
      ctx.strokeStyle = '#334155'
      ctx.lineWidth = 1
      ctx.setLineDash([4, 4])
      ctx.beginPath()
      ctx.moveTo(pad.left, zeroY)
      ctx.lineTo(w - pad.right, zeroY)
      ctx.stroke()
      ctx.setLineDash([])
    }

    // P&L curve
    ctx.beginPath()
    curve.forEach(([p, pnl], i) => {
      const x = xScale(p)
      const y = yScale(pnl)
      if (i === 0) ctx.moveTo(x, y)
      else ctx.lineTo(x, y)
    })
    ctx.strokeStyle = '#3b82f6'
    ctx.lineWidth = 2
    ctx.stroke()

    // Fill profit area green, loss area red
    curve.forEach(([p, pnl], i) => {
      if (i === 0) return
      const [prevP, prevPnl] = curve[i - 1]
      const x1 = xScale(prevP)
      const x2 = xScale(p)
      const zeroY = yScale(0)

      ctx.fillStyle = pnl >= 0 && prevPnl >= 0 ? 'rgba(34,197,94,0.15)' :
                      pnl <= 0 && prevPnl <= 0 ? 'rgba(239,68,68,0.15)' : 'transparent'
      ctx.beginPath()
      ctx.moveTo(x1, yScale(prevPnl))
      ctx.lineTo(x2, yScale(pnl))
      ctx.lineTo(x2, zeroY)
      ctx.lineTo(x1, zeroY)
      ctx.closePath()
      ctx.fill()
    })

    // Labels
    ctx.fillStyle = '#94a3b8'
    ctx.font = '10px monospace'
    ctx.textAlign = 'center'
    // X axis — strike labels
    structure.legs.forEach((leg) => {
      const x = xScale(leg.strike)
      ctx.fillText(`${leg.strike}`, x, h - 8)
    })
    // Y axis — P&L labels
    ctx.textAlign = 'right'
    ctx.fillText(`$${Math.round(maxPnl)}`, pad.left - 4, pad.top + 10)
    ctx.fillText(`$${Math.round(minPnl)}`, pad.left - 4, h - pad.bottom)
    if (minPnl < 0 && maxPnl > 0) {
      ctx.fillText('$0', pad.left - 4, yScale(0) + 4)
    }
  }, [structure])

  if (loading) return <div style={{ padding: '24px', color: 'var(--text-dim)' }}>Computing structure...</div>
  if (!structure) return <div style={{ padding: '24px', color: 'var(--text-dim)' }}>Select a symbol in Range mode</div>

  return (
    <div style={{ padding: '16px' }}>
      <h2 style={{
        fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-secondary)',
        marginBottom: '12px', textTransform: 'uppercase', letterSpacing: '0.05em',
      }}>
        {structure.structure.replace(/_/g, ' ')} — Est. P&L
      </h2>

      <canvas ref={canvasRef} style={{ width: '100%', height: '180px', borderRadius: '8px' }} />

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px', marginTop: '12px', fontSize: '0.8125rem' }}>
        <div>
          <span style={{ color: 'var(--text-dim)' }}>Est. Max Profit: </span>
          <span style={{ color: '#22c55e', fontWeight: 600, fontFamily: 'monospace' }}>${structure.max_profit}</span>
        </div>
        <div>
          <span style={{ color: 'var(--text-dim)' }}>Est. Max Loss: </span>
          <span style={{ color: '#ef4444', fontWeight: 600, fontFamily: 'monospace' }}>${structure.max_loss}</span>
        </div>
        <div>
          <span style={{ color: 'var(--text-dim)' }}>Net Credit: </span>
          <span style={{ color: 'var(--text-primary)', fontFamily: 'monospace' }}>
            Est. ${structure.net_credit > 0 ? structure.net_credit : structure.net_debit}
          </span>
        </div>
        <div>
          <span style={{ color: 'var(--text-dim)' }}>Breakevens: </span>
          <span style={{ color: 'var(--text-primary)', fontFamily: 'monospace' }}>
            {structure.breakevens.map((b) => b.toFixed(2)).join(' / ')}
          </span>
        </div>
      </div>

      <div style={{ marginTop: '12px' }}>
        <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)', marginBottom: '6px', textTransform: 'uppercase' }}>Legs</div>
        {structure.legs.map((leg, i) => (
          <div key={i} style={{
            display: 'flex', justifyContent: 'space-between', padding: '3px 0',
            fontSize: '0.8125rem', fontFamily: 'monospace', color: 'var(--text-secondary)',
          }}>
            <span>{leg.type.replace(/_/g, ' ')}</span>
            <span>${leg.strike}</span>
            <span style={{ color: leg.premium >= 0 ? '#22c55e' : '#ef4444' }}>
              Est. {leg.premium >= 0 ? '+' : ''}{leg.premium}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/RangeChart.tsx frontend/src/components/StructurePanel.tsx
git commit -m "feat: add RangeChart with range band overlay and StructurePanel with P&L diagram

RangeChart shows candles with range high/low (red/green dashed) and gravity center (blue).
StructurePanel renders canvas-based payoff curve with leg details and estimated P&L.

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Task 8: Wire Everything Together — App Layout + Header Mode Toggle

**Files:**
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/App.css`
- Modify: `frontend/src/components/Header.tsx`

- [ ] **Step 1: Update App.css for three-column layout**

Replace `frontend/src/App.css` with:

```css
.dashboard-grid {
  display: grid;
  grid-template-columns: 1fr 280px;
  gap: 0;
  height: calc(100vh - 89px); /* header + disclaimer */
}

.dashboard-main {
  border-right: 1px solid var(--border);
  overflow: auto;
}

.dashboard-sidebar {
  overflow: auto;
  display: flex;
  flex-direction: column;
}

@media (max-width: 900px) {
  .dashboard-grid {
    grid-template-columns: 1fr;
    height: auto;
  }

  .dashboard-main {
    border-right: none;
    border-bottom: 1px solid var(--border);
  }
}
```

- [ ] **Step 2: Add mode toggle to Header.tsx**

Add mode toggle buttons in the Header, after the title `<h1>` and before the symbol buttons. In `frontend/src/components/Header.tsx`, add to imports:

```typescript
import type { EngineMode } from '../types'
```

Inside the Header component, destructure `mode` and `setMode`:

```typescript
const { mode, setMode, /* ...existing destructuring */ } = useEngineStore()
```

Add mode toggle right after the `<h1>` tag and the dataAge/regime badges:

```tsx
<div style={{ display: 'flex', gap: '2px', padding: '2px', borderRadius: '6px', backgroundColor: 'var(--bg-tertiary)' }}>
  {(['confluence', 'range'] as EngineMode[]).map((m) => (
    <button
      key={m}
      onClick={() => setMode(m)}
      style={{
        padding: '4px 12px', borderRadius: '4px', border: 'none',
        cursor: 'pointer', fontSize: '0.8125rem', fontWeight: 600,
        backgroundColor: mode === m ? 'var(--accent)' : 'transparent',
        color: mode === m ? '#fff' : 'var(--text-secondary)',
        transition: 'background-color 0.2s',
        textTransform: 'capitalize',
      }}
    >
      {m}
    </button>
  ))}
</div>
```

- [ ] **Step 3: Update App.tsx to render mode-specific content**

Replace `frontend/src/App.tsx` with:

```tsx
import { useEffect } from 'react'
import { Header } from './components/Header'
import { ZoneChart } from './components/ZoneChart'
import { ZoneTable } from './components/ZoneTable'
import { RangeChart } from './components/RangeChart'
import { StructurePanel } from './components/StructurePanel'
import { TuningPanel } from './components/TuningPanel'
import { DisclaimerBanner } from './components/DisclaimerBanner'
import { useEngineStore } from './store'
import './App.css'

function initTheme() {
  const saved = localStorage.getItem('confluence-theme')
  const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches
  const theme = saved || (prefersDark ? 'dark' : 'light')
  document.documentElement.setAttribute('data-theme', theme)
}
initTheme()

export default function App() {
  const { mode, loadZones, loadMethods, loadOHLCV, loadSymbols, loadRange, loadStructure, initOverrides, error } = useEngineStore()

  useEffect(() => {
    initOverrides()
    loadSymbols()
    loadMethods()
    loadOHLCV()
    loadZones()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <div style={{ minHeight: '100vh', backgroundColor: 'var(--bg-primary)' }}>
      <Header />
      <DisclaimerBanner />
      {error && (
        <div style={{ padding: '12px 24px', backgroundColor: '#7f1d1d', color: '#fca5a5', fontSize: '0.875rem' }}>
          {error}
        </div>
      )}
      <div className="dashboard-grid">
        <div className="dashboard-main">
          {mode === 'confluence' ? <ZoneChart /> : <RangeChart />}
        </div>
        <div className="dashboard-sidebar">
          {mode === 'confluence' ? (
            <ZoneTable />
          ) : (
            <StructurePanel />
          )}
          <div style={{ borderTop: '1px solid var(--border)', flex: 1 }}>
            <TuningPanel />
          </div>
        </div>
      </div>
    </div>
  )
}
```

- [ ] **Step 4: Build frontend to verify no TypeScript errors**

Run: `cd /home/jryan/projects/personal/confluence-engine/frontend && npm run build`
Expected: Build succeeds with no errors

- [ ] **Step 5: Commit**

```bash
git add frontend/src/App.tsx frontend/src/App.css frontend/src/components/Header.tsx
git commit -m "feat: wire up two-mode dashboard with Confluence/Range toggle

App conditionally renders ZoneChart/ZoneTable (Confluence) or RangeChart/StructurePanel (Range).
Header has mode toggle. DisclaimerBanner shown persistently. TuningPanel adapts to active mode.

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Task 9: Integration Test + Deploy

**Files:**
- No new files — verification and deployment

- [ ] **Step 1: Run all backend tests**

Run: `cd /home/jryan/projects/personal/confluence-engine && uv run python -m pytest tests/ -v -m "not live" --ignore=tests/test_methods`
Expected: All tests PASS

- [ ] **Step 2: Build frontend**

Run: `cd /home/jryan/projects/personal/confluence-engine/frontend && npm run build`
Expected: Build succeeds

- [ ] **Step 3: Start API and test manually**

```bash
cd /home/jryan/projects/personal/confluence-engine
uv run python scripts/warm_cache.py
uv run uvicorn confluence_engine.api.app:create_app --factory --host 0.0.0.0 --port 8000
```

Verify in browser:
1. Open http://localhost:5173 (or 5174)
2. Click "Range" tab — should show range analysis
3. Adjust lookback slider — chart should update
4. See P&L diagram in sidebar
5. Click "Confluence" — should switch back to S/R zones
6. Disclaimer banner visible at all times
7. Override badge appears when sliders are moved

- [ ] **Step 4: Deploy to Railway**

```bash
cd /home/jryan/projects/personal/confluence-engine/frontend && npm run build
cd /home/jryan/projects/personal/confluence-engine
git add -A && git commit -m "build: rebuild frontend for Railway deploy"
git push origin main
railway up -d --message "Phase 1: Range mode + Live Tuning"
```

- [ ] **Step 5: Verify Railway deployment**

Run: `railway service status`
Expected: Status SUCCESS

Test: `curl -s https://confluence-engine-production-309b.up.railway.app/api/range/TSLA | python3 -m json.tool | head -5`
Expected: JSON with `range_score`, `range_high`, `range_low`
