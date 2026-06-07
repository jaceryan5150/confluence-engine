---
title: "feat: Regime Detection + Homeostasis (Sprint 4)"
type: feat
status: active
date: 2026-03-08
origin: docs/confluence-engine-blueprint-v2.md
deepened: 2026-03-08
---

# feat: Regime Detection + Homeostasis (Sprint 4)

## Enhancement Summary

**Deepened on:** 2026-03-08
**Agents used:** kieran-python-reviewer, architecture-strategist, performance-oracle, security-sentinel, code-simplicity-reviewer, pattern-recognition-specialist, best-practices-researcher, framework-docs-researcher

### Key Improvements from Review
1. **Use Pydantic BaseModel everywhere** — not dataclass. Unanimous across 4 reviewers.
2. **Fix weight composition** — `effective_weight = method_weight (weights.json) × regime_multiplier`. The `base_weight` on each Level stays as-is in Scorer (avoids double-counting).
3. **Typed config models** — `RegimeConfig` Pydantic model instead of raw `dict` for config params. Validates at startup, catches typos.
4. **Compute ATR once, share** — Eliminate redundant ATR computation across pipeline, regime detector, and methods.
5. **Sparse regime multipliers** — Methods not listed in a regime default to 1.0. Cuts config from 40 entries to ~12-16.
6. **OHLCV sanity checks** — Guard against zero prices, inverted bars, and insufficient data before regime classification.
7. **Place modules in `engine/`** — Not a separate `regime/` package. Consistent with existing pattern, extract later if needed.

### Simplifications Applied
- Removed `confidence` field from RegimeState (YAGNI — nothing consumes it)
- Removed `CalibrationResult.adjusted` boolean (unnecessary conditional)
- Removed `ModulatedParams` wrapper class (return `dict[str, float]` directly)
- Removed `GET /api/regime/{symbol}` endpoint (regime already in zones meta)
- Removed zone width ceiling (unreachable for configured instruments)
- Grade calibrator inlined into scorer as a method, not a separate module

---

## Overview

Transform the Confluence Engine from a static scoring pipeline into an adaptive system that detects market regime (trending/ranging/volatile/compressed) and modulates method weights, zone width, and grade thresholds accordingly. This is Sprint 4 from the v2 blueprint — the first step toward a "living system" that self-regulates based on market conditions.

**Current state:** 10 methods, full pipeline, FastAPI API, React dashboard with auto-refresh, DuckDB cache with TTL, 115+ passing tests. The system treats all market conditions identically — same weights, same thresholds, same zone width formula.

**Target state:** The system classifies current market regime per-symbol and adjusts its parameters automatically. A TRENDING market boosts Fibonacci and MA Cluster while dampening Bollinger. A VOLATILE market widens zone clusters. Grade thresholds adapt to maintain meaningful A/B/C distributions.

## Problem Statement / Motivation

Markets cycle through distinct regimes. Methods that produce strong levels in range-bound markets (VWAP, Bollinger) fail in trends, and vice versa. The current engine weights all methods equally regardless of conditions, producing noisy or misleading confluence signals in certain regimes.

The v2 blueprint's metaphor is apt: this is the engine's "autonomic nervous system" — adjusting parameters the way pupils adjust to light, without requiring manual intervention.

## Proposed Solution

### Architecture: Layered, Config-Driven

Add three new modules inside `engine/`, keeping the current pipeline structure intact:

1. **`engine/detector.py`** — Pure-function regime classifier using ADX, ATR ratio, MA alignment
2. **`engine/modulator.py`** — Applies per-regime weight multipliers from config, returns effective weights
3. **Grade calibration** — Inlined into `Scorer` as a post-scoring regrade method

No new persistence layer in Sprint 4. Regime is computed fresh each pipeline run from already-fetched OHLCV data (stateless). Circuit breakers and accuracy tracking are deferred to Sprint 5 (Flywheel) where the outcome logging infrastructure provides the accuracy data they need.

### Design Decisions

**Defer circuit breakers to Sprint 5.** Circuit breakers require accuracy tracking, which requires outcome logging (was a zone a reversal, breakout, or untested?). That infrastructure belongs in the Flywheel sprint. Sprint 4 focuses on the stateless components: detect regime, modulate weights, adapt zone width, calibrate grades.

**Regime config in YAML, not code.** All thresholds and weight multipliers live in `config/regime.yaml`, validated at startup by a Pydantic config model. Typos and out-of-range values fail fast.

**Grade calibration uses floor thresholds.** Percentile-based grading with absolute score floors — never labels a weak zone as "A". If all zones score below 5.0, there are zero A-grade zones that day.

**Two weight layers, not three.** `effective_weight = method_weight (from weights.json) × regime_multiplier`. The `base_weight` on each Level is already multiplied inside `Scorer.score()` — adding regime_multiplier there would double-count. The regime multiplier modifies the method-level weight only.

**Sparse regime multipliers.** Only methods with strong regime sensitivity are listed in config. Unlisted methods default to multiplier 1.0. This cuts 40 config entries to ~12-16 meaningful ones.

**Compute shared ATR once.** Pipeline computes ATR(14) once and passes it to both zone width calculation and regime detection, eliminating ~4ms of redundant pandas_ta calls per run.

### Research Insights

**ADX thresholds (industry consensus):**
- ADX < 20 → ranging/no trend
- ADX 20-25 → transitional (dead zone for hysteresis)
- ADX > 25 → trending
- For futures specifically, some practitioners use 22/28 entry/exit thresholds due to higher directional persistence.

**ADX warmup:** pandas_ta ADX needs ~40 bars (not 28) for stable values: 14 for TR smoothing + 14 for DI smoothing + 14 for ADX smoothing. With 126 daily bars, ~86 valid readings.

**Hysteresis pattern (Schmitt trigger):** Use separate enter/exit thresholds to prevent flapping. Entry to "trending" requires ADX > 25; exit requires ADX < 20. The 20-25 band is the dead zone where current state is held.

**ATR inconsistency found:** Pipeline uses `pandas_ta.atr()` (RMA/Wilder's smoothing) while `atr_envelopes.py` and `keltner.py` use manual SMA-based ATR. These produce different values. Sprint 4 should standardize on `pandas_ta.atr()` for the shared computation.

**References:**
- [Spot and Stick to Trends with ADX - Charles Schwab](https://www.schwab.com/learn/story/spot-and-stick-to-trends-with-adx-and-rsi)
- [Rage Against the Regimes - QuantConnect Forum](https://www.quantconnect.com/forum/discussion/14818/) — HMM-based regime switching "did not perform in any meaningful way" for many practitioners
- [Market Regimes Explained - LuxAlgo](https://www.luxalgo.com/blog/market-regimes-explained-build-winning-trading-strategies/)

## Technical Approach

### Phase 1: Config + Models

New config: `config/regime.yaml`
New models in `src/confluence_engine/models.py`

```python
# models.py additions
from __future__ import annotations
from pydantic import BaseModel, ConfigDict, field_validator
from typing import Literal

Regime = Literal["trending", "ranging", "volatile", "compressed"]

class RegimeState(BaseModel):
    """Detected market regime with indicator values."""
    model_config = ConfigDict(frozen=True)

    regime: Regime
    adx: float
    atr_ratio: float  # current ATR / SMA(ATR, 20)
    ma_aligned: bool
```

```python
# Typed config models (also in models.py or a new config_models.py)
class DetectionConfig(BaseModel):
    adx_trending_threshold: float = 25.0
    adx_ranging_threshold: float = 20.0
    atr_volatile_threshold: float = 1.3
    atr_compressed_threshold: float = 0.7
    ma_periods: list[int] = [9, 21, 50]
    min_bars: int = 40

    @field_validator("adx_trending_threshold")
    @classmethod
    def adx_trending_sane(cls, v: float) -> float:
        if not (10.0 <= v <= 50.0):
            raise ValueError(f"adx_trending_threshold must be 10-50, got {v}")
        return v

class ZoneWidthConfig(BaseModel):
    base_multiplier: float = 0.15
    volatile_scale: float = 1.5
    compressed_scale: float = 0.7
    floor: float = 1.0

class GradingConfig(BaseModel):
    mode: Literal["fixed", "percentile"] = "percentile"
    a_percentile: float = 0.15
    b_percentile: float = 0.50
    min_score_a: float = 5.0
    min_score_b: float = 3.0
    min_zones: int = 10  # skip calibration below this

class RegimeConfig(BaseModel):
    detection: DetectionConfig = DetectionConfig()
    modulation: dict[str, dict[str, float]] = {}
    zone_width: ZoneWidthConfig = ZoneWidthConfig()
    grading: GradingConfig = GradingConfig()

    @field_validator("modulation")
    @classmethod
    def validate_multipliers(cls, v: dict) -> dict:
        for regime, methods in v.items():
            for method, mult in methods.items():
                if not (0.1 <= mult <= 5.0):
                    raise ValueError(f"Multiplier for {method} in {regime} must be 0.1-5.0, got {mult}")
        return v
```

```yaml
# config/regime.yaml — sparse multipliers, unlisted methods default to 1.0
detection:
  adx_trending_threshold: 25
  adx_ranging_threshold: 20
  atr_volatile_threshold: 1.3
  atr_compressed_threshold: 0.7
  ma_periods: [9, 21, 50]
  min_bars: 40

modulation:
  trending:
    fibonacci: 1.4
    ma_cluster: 1.4
    bollinger: 0.7
    camarilla: 0.7
    vwap_bands: 0.8
  ranging:
    vwap_bands: 1.4
    bollinger: 1.4
    camarilla: 1.3
    standard_pivots: 1.3
    fibonacci: 0.7
    ma_cluster: 0.7
  volatile:
    prior_session: 1.3
    camarilla: 1.3
    atr_envelopes: 1.3
    ma_cluster: 0.6
    bollinger: 0.7
  compressed:
    bollinger: 1.4
    keltner: 1.4
    vwap_bands: 1.2

zone_width:
  base_multiplier: 0.15
  volatile_scale: 1.5
  compressed_scale: 0.7
  floor: 1.0

grading:
  mode: percentile
  a_percentile: 0.15
  b_percentile: 0.50
  min_score_a: 5.0
  min_score_b: 3.0
  min_zones: 10
```

### Phase 2: Regime Detector

New file: `src/confluence_engine/engine/detector.py`

```python
# src/confluence_engine/engine/detector.py
from __future__ import annotations

import logging

import pandas as pd
import pandas_ta as ta

from confluence_engine.models import DetectionConfig, Regime, RegimeState

logger = logging.getLogger(__name__)

_DEFAULT_RANGING = RegimeState(regime="ranging", adx=0.0, atr_ratio=1.0, ma_aligned=False)


def detect_regime(
    daily_df: pd.DataFrame,
    config: DetectionConfig,
    atr_series: pd.Series | None = None,
) -> RegimeState:
    """Classify market regime from daily OHLCV. Pure function, no side effects.

    Args:
        daily_df: Daily OHLCV DataFrame with at least config.min_bars rows.
        config: Typed detection configuration.
        atr_series: Pre-computed ATR(14) series to avoid redundant computation.
    """
    # Guard: insufficient data
    if daily_df is None or len(daily_df) < config.min_bars:
        logger.warning("Insufficient daily data (%d bars) for regime detection, defaulting to ranging",
                        0 if daily_df is None else len(daily_df))
        return _DEFAULT_RANGING

    # Guard: OHLCV sanity
    if (daily_df["close"] <= 0).any():
        logger.warning("Zero or negative prices in daily data, defaulting to ranging")
        return _DEFAULT_RANGING
    if (daily_df["high"] < daily_df["low"]).any():
        logger.warning("Inverted high/low bars detected, defaulting to ranging")
        return _DEFAULT_RANGING

    # 1. ADX
    adx_df = ta.adx(daily_df["high"], daily_df["low"], daily_df["close"], length=14)
    adx_col = adx_df[f"ADX_14"]
    current_adx = float(adx_col.iloc[-1]) if pd.notna(adx_col.iloc[-1]) else 0.0

    # 2. ATR ratio (current / 20-bar SMA of ATR)
    if atr_series is None:
        atr_series = ta.atr(daily_df["high"], daily_df["low"], daily_df["close"], length=14)
    if atr_series is None or atr_series.empty:
        return _DEFAULT_RANGING
    current_atr = float(atr_series.iloc[-1])
    avg_atr = float(atr_series.rolling(20).mean().iloc[-1])
    atr_ratio = current_atr / avg_atr if avg_atr > 0 else 1.0

    # Guard: ATR ratio sanity
    if not (0.01 <= atr_ratio <= 100.0):
        logger.warning("ATR ratio out of sane bounds: %.2f, defaulting to ranging", atr_ratio)
        return _DEFAULT_RANGING

    # 3. MA alignment
    ma_values = [float(daily_df["close"].rolling(p).mean().iloc[-1])
                 for p in config.ma_periods]
    ascending = all(ma_values[i] < ma_values[i+1] for i in range(len(ma_values)-1))
    descending = all(ma_values[i] > ma_values[i+1] for i in range(len(ma_values)-1))
    ma_aligned = ascending or descending

    # 4. Classification (volatility overrides first, then trend strength)
    if atr_ratio > config.atr_volatile_threshold:
        regime: Regime = "volatile"
    elif atr_ratio < config.atr_compressed_threshold:
        regime = "compressed"
    elif current_adx > config.adx_trending_threshold and ma_aligned:
        regime = "trending"
    elif current_adx < config.adx_ranging_threshold:
        regime = "ranging"
    else:
        regime = "ranging"  # transitional zone defaults to ranging (conservative)

    return RegimeState(regime=regime, adx=current_adx, atr_ratio=atr_ratio, ma_aligned=ma_aligned)
```

### Phase 3: Weight Modulator

New file: `src/confluence_engine/engine/modulator.py`

```python
# src/confluence_engine/engine/modulator.py
from __future__ import annotations

from confluence_engine.models import RegimeState


def modulate_weights(
    regime: RegimeState,
    method_weights: dict[str, float],
    modulation_config: dict[str, dict[str, float]],
) -> dict[str, float]:
    """Apply regime-based multipliers to method weights. Pure function.

    Args:
        regime: Current detected regime state.
        method_weights: Base method weights from weights.json.
        modulation_config: Per-regime sparse multiplier maps from regime.yaml.

    Returns:
        dict of method_name -> effective_weight (clamped to [0.1, 3.0]).
    """
    multipliers = modulation_config.get(regime.regime, {})
    effective = {}
    for method, weight in method_weights.items():
        regime_mult = multipliers.get(method, 1.0)
        effective[method] = max(0.1, min(3.0, weight * regime_mult))
    return effective
```

### Phase 4: Adaptive Zone Width + Grade Calibration

Modify `pipeline.py:_compute_zone_width()` to accept shared ATR and regime:

```python
def _compute_zone_width(self, current_atr: float, regime: RegimeState) -> float:
    if current_atr <= 0:
        return 5.0
    base = current_atr * self.regime_config.zone_width.base_multiplier
    # Regime scaling
    if regime.regime == "volatile":
        base *= self.regime_config.zone_width.volatile_scale
    elif regime.regime == "compressed":
        base *= self.regime_config.zone_width.compressed_scale
    return max(base, self.regime_config.zone_width.floor)
```

Grade calibration inlined into `Scorer` as a post-scoring method:

```python
# In scorer.py — add method
def calibrate_grades(self, scored: list[ScoredZone], config: GradingConfig) -> list[ScoredZone]:
    """Regrade zones using percentile-based thresholds with absolute score floors."""
    if config.mode != "percentile" or len(scored) < config.min_zones:
        return scored  # use fixed grades from score()

    # Zones are already sorted by score descending from score_zones()
    scores = [sz.score for sz in scored]
    n = len(scores)
    a_idx = max(0, int(n * config.a_percentile) - 1)
    b_idx = max(0, int(n * config.b_percentile) - 1)
    a_threshold = max(scores[a_idx], config.min_score_a)
    b_threshold = max(scores[b_idx], config.min_score_b)

    # Enforce A > B ordering
    if a_threshold <= b_threshold:
        a_threshold = b_threshold + 0.5

    regraded = []
    for sz in scored:
        if sz.score >= a_threshold:
            grade = "A"
        elif sz.score >= b_threshold:
            grade = "B"
        else:
            grade = "C"
        regraded.append(sz.model_copy(update={"grade": grade}))
    return regraded
```

### Phase 5: Pipeline Integration

```python
# pipeline.py _run() — the full revised flow
def _run(self, symbol: str, force: bool = False) -> PipelineResult:
    # 1. Fetch data (unchanged)
    ohlcv = self.fetcher.fetch(symbol, list(all_timeframes), force=force)

    # 2. Compute shared ATR once
    daily_df = ohlcv.get("daily")
    atr_series = None
    current_atr = 0.0
    if daily_df is not None and len(daily_df) >= 14:
        atr_series = ta.atr(daily_df["high"], daily_df["low"], daily_df["close"], length=14)
        if atr_series is not None and not atr_series.empty:
            current_atr = float(atr_series.iloc[-1])

    # 3. Detect regime (uses shared ATR)
    regime = detect_regime(daily_df, self.regime_config.detection, atr_series=atr_series)

    # 4. Modulate weights
    effective_weights = modulate_weights(regime, self.method_weights, self.regime_config.modulation)

    # 5. Compute adaptive zone width (uses shared ATR + regime)
    zone_width = self._compute_zone_width(current_atr, regime)

    # 6. Compute levels from all methods (unchanged)
    all_levels = [...]

    # 7. Cluster (uses adapted zone_width)
    zones = Clusterer(zone_width=zone_width).cluster(all_levels)

    # 8. Score with modulated weights
    scorer = Scorer(method_families=self.method_families, method_weights=effective_weights)
    scored = scorer.score_zones(zones, current_price)

    # 9. Calibrate grades
    scored = scorer.calibrate_grades(scored, self.regime_config.grading)

    # 10. Collect data ages and return
    data_age = {tf: self.fetcher.cache.data_age_seconds(symbol, tf) for tf in all_timeframes}
    return PipelineResult(zones=scored, data_age=data_age, regime=regime)
```

**Key change:** `self.scorer` created in `__init__` is removed. Scorer is instantiated per-run with modulated weights.

### Phase 6: API + Frontend

**API changes:**
- Extend `MetaResponse` with `regime: str | None = None` (backwards compatible, optional field with default)
- Extend `MethodResponse` with `effective_weight: float`
- Update `routes.py:_format_response()` to extract regime from PipelineResult
- `GET /api/methods` returns both base `weight` and `effective_weight`
- `PipelineResult` converted to Pydantic BaseModel with `regime: RegimeState | None`

**Frontend changes:**
- Regime badge in Header (color-coded: green=trending, blue=ranging, red=volatile, yellow=compressed)
- MethodWeights component shows effective weights with visual delta indicator
- Tooltip explaining current regime's effect

## System-Wide Impact

- **Interaction graph**: Pipeline._run() → shared ATR computation → detect_regime() → modulate_weights() → Scorer (per-run with effective weights) → Scorer.calibrate_grades() → PipelineResult (with regime) → routes._format_response() (extracts regime into MetaResponse) → Frontend regime badge
- **Error propagation**: If regime detection fails (insufficient data, corrupted OHLCV), return default RANGING state with baseline weights. Log warning. All downstream components work normally with 1.0x multipliers.
- **State lifecycle risks**: No new persistence in Sprint 4. Regime is stateless. No orphan state risk.
- **API surface parity**: `GET /api/methods` needs `effective_weight`. `GET /api/zones/{symbol}` meta needs `regime`. Both are additive (backwards compatible).
- **Integration test scenarios**:
  1. Pipeline with TRENDING synthetic data → verify Fibonacci weight boosted to 1.4x, Bollinger dampened to 0.7x
  2. Pipeline with VOLATILE synthetic data → verify zone width widened 1.5x, prior session boosted
  3. Pipeline with insufficient daily data (< 40 bars) → verify graceful fallback to ranging
  4. Grade calibrator with all low-scoring zones → verify no false A-grades (min_score_a enforced)
  5. Full API round-trip: zones response includes `regime` in meta
  6. Corrupted OHLCV (zero prices) → verify ranging fallback with warning log

## Acceptance Criteria

### Functional Requirements

- [ ] `detect_regime(daily_df)` returns correct regime for each of 4 regime types given synthetic data
- [ ] OHLCV sanity checks: zero prices, inverted bars, insufficient data all default to ranging
- [ ] Weight modulation: `method_weight × regime_multiplier` — effective weights clamped to [0.1, 3.0]
- [ ] Unlisted methods default to regime multiplier 1.0
- [ ] Adaptive zone width widens in VOLATILE (1.5x), tightens in COMPRESSED (0.7x), baseline in TRENDING/RANGING
- [ ] Zone width floor of 1.0 enforced
- [ ] Grade calibrator uses percentile-based grading with absolute score floors
- [ ] Grade calibrator skipped when fewer than 10 zones
- [ ] A-threshold always greater than B-threshold (invariant enforced)
- [ ] API response includes `regime` in meta
- [ ] `GET /api/methods` returns `effective_weight` alongside base `weight`
- [ ] Frontend displays current regime as color-coded badge
- [ ] Frontend MethodWeights shows effective weights
- [ ] Insufficient data (< 40 daily bars) falls back to RANGING with warning log

### Non-Functional Requirements

- [ ] Pipeline latency increase < 10ms typical (shared ATR eliminates redundant compute)
- [ ] All regime config validated by Pydantic model at startup (fail fast on bad config)
- [ ] All config in `config/regime.yaml` (no hardcoded thresholds)
- [ ] Existing 115+ tests still pass (backwards compatible)
- [ ] `from __future__ import annotations` in all new files
- [ ] `yaml.safe_load()` for regime.yaml loading

### Testing Requirements

- [ ] Unit tests for `detect_regime()` with synthetic data for all 4 regimes + edge cases (6+ tests)
- [ ] Unit tests for OHLCV sanity guards: zero prices, inverted bars, NaN ADX (3+ tests)
- [ ] Unit tests for `modulate_weights()`: composition, sparse config, clamping (4+ tests)
- [ ] Unit tests for `calibrate_grades()`: distribution adjustment, floor enforcement, A>B invariant, small zone count skip (5+ tests)
- [ ] Unit tests for adaptive zone width with floor enforcement (2+ tests)
- [ ] Integration test: full pipeline with regime → verify scored zones reflect modulated weights
- [ ] API test: zones response includes regime metadata
- [ ] Conftest fixtures: synthetic OHLCV for trending, ranging, volatile, compressed regimes
- [ ] Test helper: `make_regime_state()` factory function

## Implementation Order

```
1.  config/regime.yaml                           # Config first — sparse multipliers
2.  src/confluence_engine/models.py              # Add RegimeState, RegimeConfig, DetectionConfig, etc.
3.  src/confluence_engine/engine/detector.py     # detect_regime() pure function
4.  tests/conftest.py                            # Add regime-specific OHLCV fixtures
5.  tests/test_detector.py                       # 4 regimes + edge cases + sanity guards
6.  src/confluence_engine/engine/modulator.py    # modulate_weights() pure function
7.  tests/test_modulator.py                      # Weight composition + clamping tests
8.  Modify engine/scorer.py                      # Add calibrate_grades() method
9.  tests/test_scorer.py                         # Calibration tests (distribution, floors, invariants)
10. Modify engine/pipeline.py                    # Wire regime into _run(), shared ATR, remove self.scorer
10a. Move import pandas_ta to module level       # Cleanup: remove try/except in hot path
11. tests/test_pipeline_regime.py                # Integration test with regime
12. Modify models.py                             # Add regime to MetaResponse, effective_weight to MethodResponse
13. Modify api/routes.py                         # Update _format_response() for regime metadata
14. tests/test_api.py                            # Update API tests for regime in meta
15. Frontend: types.ts, store.ts                 # Add regime types + state
16. Frontend: Header.tsx                         # Regime badge
17. Frontend: MethodWeights.tsx                  # Effective weight display
```

## Dependencies & Risks

**Dependencies:**
- `pandas_ta` for ADX calculation (already a dependency — locked at 0.4.71b0)
- Sufficient daily OHLCV data (6mo lookback already configured — no change needed)

**Risks:**
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Regime flapping near thresholds | Medium | Low (Sprint 4 is stateless) | Dead-zone between ADX 20-25 defaults to current state. Sprint 5 adds Schmitt-trigger hysteresis with `previous_regime` parameter |
| Weight multiplier tuning | High | Low | Config-driven, sparse, easy to adjust. Start conservative (multipliers near 1.0) |
| Calibrator edge cases | Low | Medium | A>B invariant enforced, min zone count skip, absolute score floors |
| ADX instability on thin data | Low | Low | min_bars=40 guard, sanity checks, default to ranging |
| ATR SMA vs RMA inconsistency | Known | Low | Sprint 4 standardizes on pandas_ta RMA for shared computation |

## Sprint 5 Extension Points

Sprint 4 leaves clean seams for Sprint 5 (Flywheel + Active Inference):

- **`RegimeState` in PipelineResult** — Sprint 5 outcome logger knows what regime was active when zones were scored
- **`detect_regime()` accepts `previous_regime` parameter** (default None) — Sprint 5 adds hysteresis by passing prior state
- **`effective_weights` in PipelineResult** — Sprint 5 can reconstruct scoring context for outcome analysis
- **`GradingConfig` extracted** — Sprint 5 can make grading regime-aware
- **Per-run Scorer pattern** — Sprint 5 doesn't need to change Scorer init, just pass different weights

## What's Explicitly NOT in Sprint 4

- **Circuit breakers** — Deferred to Sprint 5 (needs outcome/accuracy tracking from Flywheel)
- **Accuracy tracking / persistence** — Deferred to Sprint 5
- **Regime history persistence / hysteresis** — Stateless in Sprint 4; Sprint 5 adds via `previous_regime`
- **Regime transition alerts** — Sprint 5 or 6
- **Social/stigmergic traces** — Sprint 6
- **Separate `regime/` package** — Extract from `engine/` if/when regime grows substantially

## Sources & References

- **Origin:** [docs/confluence-engine-blueprint-v2.md](docs/confluence-engine-blueprint-v2.md) — Sprint 4 specification (lines 541-546), regime detection design (lines 366-409), homeostasis design (lines 83-123)
- **Industry research:**
  - [ADX thresholds: Charles Schwab guide](https://www.schwab.com/learn/story/spot-and-stick-to-trends-with-adx-and-rsi) — 20/25 thresholds
  - [Regime detection approaches: LuxAlgo](https://www.luxalgo.com/blog/market-regimes-explained-build-winning-trading-strategies/)
  - [Hysteresis: Schmitt trigger / deadband pattern](https://en.wikipedia.org/wiki/Deadband)
  - [HMM skepticism: QuantConnect forum](https://www.quantconnect.com/forum/discussion/14818/) — rule-based preferred
- **Key files:**
  - `src/confluence_engine/engine/pipeline.py` — Main integration point, shared ATR at line 114-130
  - `src/confluence_engine/engine/scorer.py:26-29` — Weight application (base_weight × method_weight)
  - `src/confluence_engine/engine/scorer.py:40-45` — Current hardcoded grade thresholds
  - `src/confluence_engine/models.py` — All Pydantic domain models
  - `src/confluence_engine/api/routes.py:99` — `_format_response()` needs regime metadata
  - `config/weights.json` — Method weights (regime multiplier applies to these)
  - `config/methods.yaml` — Method configs with base_weight per-Level
