# Sprint 2: Full Method Suite Design

**Date:** 2026-03-07
**Status:** Approved

## Overview

Add 6 remaining technical analysis methods to complete the 10-method suite. Each follows the existing Method protocol pattern: `@register_method`, `compute_levels(ohlcv) -> list[Level]`, config-driven via `methods.yaml`.

## Methods

### 1. Fibonacci Retracements
- **Family:** `fibonacci`
- **Input:** Daily/weekly OHLCV, swing high/low over lookback (default 50 bars)
- **Output:** 5 levels per timeframe — 23.6%, 38.2%, 50%, 61.8%, 78.6%
- **Direction:** Above current close = resistance, below = support
- **Swing detection:** Highest high and lowest low in lookback window
- **Config:** `lookback: 50`, `timeframes: [daily, weekly]`, `base_weight: 1.1`

### 2. Keltner Channels
- **Family:** `envelope`
- **Input:** Daily OHLCV, needs 20+ bars for EMA + ATR
- **Output:** 3 levels per timeframe — center EMA, upper (EMA + multiplier * ATR), lower
- **Config:** `ema_period: 20`, `atr_period: 10`, `multiplier: 1.5`, `timeframes: [daily]`, `base_weight: 1.0`

### 3. Bollinger Bands
- **Family:** `envelope`
- **Input:** Daily/weekly OHLCV, needs 20+ bars for SMA + std dev
- **Output:** 3 levels per timeframe — middle SMA, upper (SMA + 2sigma), lower
- **Config:** `period: 20`, `std_dev: 2.0`, `timeframes: [daily]`, `base_weight: 1.0`

### 4. Moving Average Cluster
- **Family:** `moving_average`
- **Input:** Daily OHLCV
- **Output:** 1 level per MA period — SMA at configurable periods
- **Direction:** Price above MA = support, below = resistance
- **Config:** `periods: [9, 21, 50, 100, 200]`, `timeframes: [daily]`, `base_weight: 0.8`

### 5. Volume Profile
- **Family:** `volume`
- **Input:** Intraday bars preferred, daily fallback
- **Output:** 3 levels — POC, VAH, VAL
- **Algorithm:** Bucket prices into bins (ATR/10 width), sum volume per bin. POC = highest volume bin. Value Area = 70% of total volume expanding from POC.
- **Fallback:** Daily bars with typical price * volume over lookback
- **Config:** `lookback: 30`, `value_area_pct: 0.7`, `timeframes: [intraday, daily]`, `base_weight: 1.3`

### 6. ATR Envelopes
- **Family:** `envelope`
- **Input:** Daily OHLCV, needs 14+ bars
- **Output:** 5 levels — center close, +/- 1 ATR, +/- 2 ATR
- **Config:** `atr_period: 14`, `multipliers: [1, 2]`, `timeframes: [daily]`, `base_weight: 0.9`

## Family Distribution

| Family | Methods |
|--------|---------|
| pivot | standard_pivots, camarilla |
| session | prior_session |
| volume | vwap_bands, volume_profile |
| envelope | keltner, bollinger, atr_envelopes |
| fibonacci | fibonacci |
| moving_average | ma_cluster |

## Architecture

No engine changes. Per method: new file in `methods/`, `@register_method` decorator, import in `registry.py`, entry in `methods.yaml`, weight in `weights.json`.

## Testing

Each method gets a test file in `tests/test_methods/` asserting: level count, direction correctness, label format, mathematical accuracy for known inputs, graceful handling of insufficient data.

## Dependencies

None new. All methods use pandas + numpy (already installed).
