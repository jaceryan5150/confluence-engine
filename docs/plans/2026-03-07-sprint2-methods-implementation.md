# Sprint 2: Full Method Suite Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add 6 remaining technical analysis methods (Fibonacci, Keltner, Bollinger, MA Cluster, Volume Profile, ATR Envelopes) to complete the 10-method suite.

**Architecture:** Each method is a standalone class with `@register_method` decorator, implementing `compute_levels(ohlcv) -> list[Level]`. Registry imports trigger registration. Config via `methods.yaml`, weights via `weights.json`.

**Tech Stack:** Python 3.12, pandas, numpy (all existing)

---

### Task 1: Extended Test Fixture Data

Several new methods need 20-200 bar lookback. The existing `conftest.py` fixtures only have 5 daily bars. Add extended fixtures without breaking existing tests.

**Files:**
- Modify: `tests/conftest.py`

**Step 1: Add extended daily fixture**

Add a 200-bar daily fixture for methods needing long lookback:

```python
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
```

Add `import numpy as np` at the top of conftest.py.

**Step 2: Add extended ohlcv_dict fixture**

```python
@pytest.fixture
def extended_ohlcv_dict(extended_daily_ohlcv, weekly_ohlcv) -> dict[str, pd.DataFrame]:
    """OHLCV dict with 200-bar daily data for long-lookback methods."""
    return {"daily": extended_daily_ohlcv, "weekly": weekly_ohlcv}
```

**Step 3: Run existing tests to confirm no breakage**

Run: `uv run pytest -m "not live" --tb=short -q`
Expected: 60 passed, 2 deselected

**Step 4: Commit**

```
git add tests/conftest.py
git commit -m "test: add 200-bar extended OHLCV fixture for long-lookback methods"
```

---

### Task 2: Bollinger Bands

**Files:**
- Create: `src/confluence_engine/methods/bollinger.py`
- Create: `tests/test_methods/test_bollinger.py`
- Modify: `src/confluence_engine/methods/registry.py` (add import)
- Modify: `config/methods.yaml` (add config)
- Modify: `config/weights.json` (add weight)

**Step 1: Write tests**

```python
import numpy as np

from confluence_engine.methods.bollinger import BollingerBands


class TestBollingerBands:
    def setup_method(self):
        self.method = BollingerBands(config={
            "base_weight": 1.0,
            "family": "envelope",
            "timeframes": ["daily"],
            "period": 20,
            "std_dev": 2.0,
        })

    def test_produces_3_levels(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]
        assert len(daily) == 3  # middle, upper, lower

    def test_middle_is_sma(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        middle = next(l for l in levels if l.label == "BB Mid")
        df = extended_ohlcv_dict["daily"]
        expected_sma = float(df["close"].iloc[-20:].mean())
        assert abs(middle.price - expected_sma) < 0.01

    def test_bands_symmetric_around_middle(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        middle = next(l for l in levels if l.label == "BB Mid").price
        upper = next(l for l in levels if l.label == "BB Upper").price
        lower = next(l for l in levels if l.label == "BB Lower").price
        assert abs((upper - middle) - (middle - lower)) < 0.01

    def test_upper_is_resistance_lower_is_support(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        upper = next(l for l in levels if l.label == "BB Upper")
        lower = next(l for l in levels if l.label == "BB Lower")
        assert upper.direction == "resistance"
        assert lower.direction == "support"

    def test_insufficient_data_returns_empty(self):
        import pandas as pd
        short = pd.DataFrame({
            "open": [100.0] * 5, "high": [105.0] * 5,
            "low": [95.0] * 5, "close": [102.0] * 5,
            "volume": [1000] * 5,
        }, index=pd.date_range("2026-01-01", periods=5, freq="B"))
        levels = self.method.compute_levels({"daily": short})
        assert len(levels) == 0

    def test_weight_from_config(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        assert all(l.base_weight == 1.0 for l in levels)
```

**Step 2: Implement**

```python
from __future__ import annotations

import pandas as pd

from confluence_engine.methods.registry import register_method
from confluence_engine.models import Level


@register_method("bollinger")
class BollingerBands:
    """Bollinger Bands: SMA +/- N standard deviations."""

    name = "bollinger"

    def __init__(self, config: dict):
        self.family = config.get("family", "envelope")
        self.base_weight = config.get("base_weight", 1.0)
        self.timeframes = config.get("timeframes", ["daily"])
        self.period = config.get("period", 20)
        self.std_dev = config.get("std_dev", 2.0)

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or len(df) < self.period:
                continue

            closes = df["close"].iloc[-self.period:]
            sma = float(closes.mean())
            std = float(closes.std(ddof=0))
            date_str = str(df.index[-1].date())

            levels.append(Level(
                price=round(sma, 2), method=self.name, label="BB Mid",
                timeframe=tf, direction="neutral",
                temporal_origin=date_str, base_weight=self.base_weight,
            ))
            levels.append(Level(
                price=round(sma + self.std_dev * std, 2), method=self.name,
                label="BB Upper", timeframe=tf, direction="resistance",
                temporal_origin=date_str, base_weight=self.base_weight,
            ))
            levels.append(Level(
                price=round(sma - self.std_dev * std, 2), method=self.name,
                label="BB Lower", timeframe=tf, direction="support",
                temporal_origin=date_str, base_weight=self.base_weight,
            ))
        return levels
```

**Step 3: Register in registry.py**

Add import block after the vwap_bands import:

```python
try:
    from confluence_engine.methods import bollinger  # noqa: F401
except ImportError:
    logger.debug("bollinger module not available")
```

**Step 4: Add to methods.yaml**

```yaml
bollinger:
  enabled: true
  base_weight: 1.0
  family: envelope
  timeframes: [daily]
  period: 20
  std_dev: 2.0
```

**Step 5: Add to weights.json**

Add `"bollinger": 1.0` entry.

**Step 6: Run tests**

Run: `uv run pytest tests/test_methods/test_bollinger.py -v`
Expected: 6 passed

Run: `uv run pytest -m "not live" --tb=short -q`
Expected: All pass, no regressions

**Step 7: Commit**

```
git add src/confluence_engine/methods/bollinger.py tests/test_methods/test_bollinger.py \
  src/confluence_engine/methods/registry.py config/methods.yaml config/weights.json
git commit -m "feat: add Bollinger Bands method (SMA +/- 2σ envelope)"
```

---

### Task 3: Keltner Channels

**Files:**
- Create: `src/confluence_engine/methods/keltner.py`
- Create: `tests/test_methods/test_keltner.py`
- Modify: `src/confluence_engine/methods/registry.py`
- Modify: `config/methods.yaml`
- Modify: `config/weights.json`

**Step 1: Write tests**

```python
import pandas as pd

from confluence_engine.methods.keltner import KeltnerChannels


class TestKeltnerChannels:
    def setup_method(self):
        self.method = KeltnerChannels(config={
            "base_weight": 1.0,
            "family": "envelope",
            "timeframes": ["daily"],
            "ema_period": 20,
            "atr_period": 10,
            "multiplier": 1.5,
        })

    def test_produces_3_levels(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]
        assert len(daily) == 3  # center, upper, lower

    def test_center_is_ema(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        center = next(l for l in levels if l.label == "KC Mid")
        df = extended_ohlcv_dict["daily"]
        expected_ema = float(df["close"].ewm(span=20, adjust=False).mean().iloc[-1])
        assert abs(center.price - expected_ema) < 0.01

    def test_upper_is_resistance_lower_is_support(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        upper = next(l for l in levels if l.label == "KC Upper")
        lower = next(l for l in levels if l.label == "KC Lower")
        assert upper.direction == "resistance"
        assert lower.direction == "support"

    def test_insufficient_data_returns_empty(self):
        short = pd.DataFrame({
            "open": [100.0] * 5, "high": [105.0] * 5,
            "low": [95.0] * 5, "close": [102.0] * 5,
            "volume": [1000] * 5,
        }, index=pd.date_range("2026-01-01", periods=5, freq="B"))
        levels = self.method.compute_levels({"daily": short})
        assert len(levels) == 0

    def test_weight_from_config(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        assert all(l.base_weight == 1.0 for l in levels)
```

**Step 2: Implement**

```python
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
```

**Step 3: Register, config, weight**

Registry import (same pattern as Task 2):
```python
try:
    from confluence_engine.methods import keltner  # noqa: F401
except ImportError:
    logger.debug("keltner module not available")
```

methods.yaml:
```yaml
keltner:
  enabled: true
  base_weight: 1.0
  family: envelope
  timeframes: [daily]
  ema_period: 20
  atr_period: 10
  multiplier: 1.5
```

weights.json: Add `"keltner": 1.0`

**Step 4: Run tests**

Run: `uv run pytest tests/test_methods/test_keltner.py -v`
Expected: 5 passed

Run: `uv run pytest -m "not live" --tb=short -q`
Expected: All pass

**Step 5: Commit**

```
git add src/confluence_engine/methods/keltner.py tests/test_methods/test_keltner.py \
  src/confluence_engine/methods/registry.py config/methods.yaml config/weights.json
git commit -m "feat: add Keltner Channels method (EMA +/- ATR envelope)"
```

---

### Task 4: ATR Envelopes

**Files:**
- Create: `src/confluence_engine/methods/atr_envelopes.py`
- Create: `tests/test_methods/test_atr_envelopes.py`
- Modify: `src/confluence_engine/methods/registry.py`
- Modify: `config/methods.yaml`
- Modify: `config/weights.json`

**Step 1: Write tests**

```python
import pandas as pd

from confluence_engine.methods.atr_envelopes import ATREnvelopes


class TestATREnvelopes:
    def setup_method(self):
        self.method = ATREnvelopes(config={
            "base_weight": 0.9,
            "family": "envelope",
            "timeframes": ["daily"],
            "atr_period": 14,
            "multipliers": [1, 2],
        })

    def test_produces_5_levels(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]
        # center + (+1ATR, -1ATR, +2ATR, -2ATR) = 5
        assert len(daily) == 5

    def test_center_is_current_close(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        center = next(l for l in levels if l.label == "ATR Center")
        expected = float(extended_ohlcv_dict["daily"]["close"].iloc[-1])
        assert abs(center.price - expected) < 0.01

    def test_envelopes_symmetric(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        center = next(l for l in levels if l.label == "ATR Center").price
        plus1 = next(l for l in levels if l.label == "+1 ATR").price
        minus1 = next(l for l in levels if l.label == "-1 ATR").price
        assert abs((plus1 - center) - (center - minus1)) < 0.01

    def test_directions_correct(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        for l in levels:
            if "+" in l.label:
                assert l.direction == "resistance"
            elif "-" in l.label:
                assert l.direction == "support"
            else:
                assert l.direction == "neutral"

    def test_insufficient_data_returns_empty(self):
        short = pd.DataFrame({
            "open": [100.0] * 5, "high": [105.0] * 5,
            "low": [95.0] * 5, "close": [102.0] * 5,
            "volume": [1000] * 5,
        }, index=pd.date_range("2026-01-01", periods=5, freq="B"))
        levels = self.method.compute_levels({"daily": short})
        assert len(levels) == 0
```

**Step 2: Implement**

```python
from __future__ import annotations

import pandas as pd

from confluence_engine.methods.registry import register_method
from confluence_engine.models import Level


@register_method("atr_envelopes")
class ATREnvelopes:
    """ATR Envelopes: current close +/- N * ATR."""

    name = "atr_envelopes"

    def __init__(self, config: dict):
        self.family = config.get("family", "envelope")
        self.base_weight = config.get("base_weight", 0.9)
        self.timeframes = config.get("timeframes", ["daily"])
        self.atr_period = config.get("atr_period", 14)
        self.multipliers = config.get("multipliers", [1, 2])

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or len(df) < self.atr_period + 1:
                continue

            close = float(df["close"].iloc[-1])
            date_str = str(df.index[-1].date())

            # True Range
            high = df["high"]
            low = df["low"]
            prev_close = df["close"].shift(1)
            tr = pd.concat([
                high - low,
                (high - prev_close).abs(),
                (low - prev_close).abs(),
            ], axis=1).max(axis=1)
            atr = float(tr.iloc[-self.atr_period:].mean())

            levels.append(Level(
                price=round(close, 2), method=self.name, label="ATR Center",
                timeframe=tf, direction="neutral",
                temporal_origin=date_str, base_weight=self.base_weight,
            ))

            for m in self.multipliers:
                levels.append(Level(
                    price=round(close + m * atr, 2), method=self.name,
                    label=f"+{m} ATR", timeframe=tf, direction="resistance",
                    temporal_origin=date_str, base_weight=self.base_weight,
                ))
                levels.append(Level(
                    price=round(close - m * atr, 2), method=self.name,
                    label=f"-{m} ATR", timeframe=tf, direction="support",
                    temporal_origin=date_str, base_weight=self.base_weight,
                ))
        return levels
```

**Step 3: Register, config, weight**

Registry: `from confluence_engine.methods import atr_envelopes`
methods.yaml:
```yaml
atr_envelopes:
  enabled: true
  base_weight: 0.9
  family: envelope
  timeframes: [daily]
  atr_period: 14
  multipliers: [1, 2]
```
weights.json: `"atr_envelopes": 0.9`

**Step 4: Run tests, commit**

Run: `uv run pytest tests/test_methods/test_atr_envelopes.py -v`
Run: `uv run pytest -m "not live" --tb=short -q`

```
git commit -m "feat: add ATR Envelopes method (close +/- N*ATR)"
```

---

### Task 5: Moving Average Cluster

**Files:**
- Create: `src/confluence_engine/methods/ma_cluster.py`
- Create: `tests/test_methods/test_ma_cluster.py`
- Modify: `src/confluence_engine/methods/registry.py`
- Modify: `config/methods.yaml`
- Modify: `config/weights.json`

**Step 1: Write tests**

```python
import pandas as pd
import numpy as np

from confluence_engine.methods.ma_cluster import MACluster


class TestMACluster:
    def setup_method(self):
        self.method = MACluster(config={
            "base_weight": 0.8,
            "family": "moving_average",
            "timeframes": ["daily"],
            "periods": [9, 21, 50, 100, 200],
        })

    def test_produces_5_levels(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        assert len(levels) == 5  # one per MA period

    def test_sma_values_correct(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        df = extended_ohlcv_dict["daily"]
        sma9 = next(l for l in levels if l.label == "SMA 9")
        expected = float(df["close"].iloc[-9:].mean())
        assert abs(sma9.price - expected) < 0.01

    def test_direction_based_on_price(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        df = extended_ohlcv_dict["daily"]
        current_price = float(df["close"].iloc[-1])
        for l in levels:
            if l.price < current_price:
                assert l.direction == "support"
            else:
                assert l.direction == "resistance"

    def test_skips_periods_exceeding_data(self):
        short = pd.DataFrame({
            "open": [100.0] * 15, "high": [105.0] * 15,
            "low": [95.0] * 15, "close": [102.0] * 15,
            "volume": [1000] * 15,
        }, index=pd.date_range("2026-01-01", periods=15, freq="B"))
        levels = self.method.compute_levels({"daily": short})
        # Only SMA 9 has enough data (15 >= 9), others need more
        assert len(levels) == 1
        assert levels[0].label == "SMA 9"

    def test_weight_from_config(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        assert all(l.base_weight == 0.8 for l in levels)
```

**Step 2: Implement**

```python
from __future__ import annotations

import pandas as pd

from confluence_engine.methods.registry import register_method
from confluence_engine.models import Level


@register_method("ma_cluster")
class MACluster:
    """Moving Average Cluster: SMA at multiple periods as S/R levels."""

    name = "ma_cluster"

    def __init__(self, config: dict):
        self.family = config.get("family", "moving_average")
        self.base_weight = config.get("base_weight", 0.8)
        self.timeframes = config.get("timeframes", ["daily"])
        self.periods = config.get("periods", [9, 21, 50, 100, 200])

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or df.empty:
                continue

            current_price = float(df["close"].iloc[-1])
            date_str = str(df.index[-1].date())

            for period in self.periods:
                if len(df) < period:
                    continue
                sma = float(df["close"].iloc[-period:].mean())
                direction = "support" if sma < current_price else "resistance"

                levels.append(Level(
                    price=round(sma, 2), method=self.name,
                    label=f"SMA {period}", timeframe=tf, direction=direction,
                    temporal_origin=date_str, base_weight=self.base_weight,
                ))
        return levels
```

**Step 3: Register, config, weight**

Registry: `from confluence_engine.methods import ma_cluster`
methods.yaml:
```yaml
ma_cluster:
  enabled: true
  base_weight: 0.8
  family: moving_average
  timeframes: [daily]
  periods: [9, 21, 50, 100, 200]
```
weights.json: `"ma_cluster": 0.8`

**Step 4: Run tests, commit**

```
git commit -m "feat: add Moving Average Cluster method (SMA at 9/21/50/100/200)"
```

---

### Task 6: Fibonacci Retracements

**Files:**
- Create: `src/confluence_engine/methods/fibonacci.py`
- Create: `tests/test_methods/test_fibonacci.py`
- Modify: `src/confluence_engine/methods/registry.py`
- Modify: `config/methods.yaml`
- Modify: `config/weights.json`

**Step 1: Write tests**

```python
import pandas as pd
import numpy as np

from confluence_engine.methods.fibonacci import FibonacciRetracements


class TestFibonacciRetracements:
    def setup_method(self):
        self.method = FibonacciRetracements(config={
            "base_weight": 1.1,
            "family": "fibonacci",
            "timeframes": ["daily"],
            "lookback": 50,
        })

    def test_produces_5_levels(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]
        assert len(daily) == 5  # 23.6%, 38.2%, 50%, 61.8%, 78.6%

    def test_levels_between_high_and_low(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        df = extended_ohlcv_dict["daily"]
        lookback = df.iloc[-50:]
        swing_high = float(lookback["high"].max())
        swing_low = float(lookback["low"].min())
        for l in levels:
            assert swing_low <= l.price <= swing_high

    def test_fib_382_correct(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        df = extended_ohlcv_dict["daily"]
        lookback = df.iloc[-50:]
        swing_high = float(lookback["high"].max())
        swing_low = float(lookback["low"].min())
        rng = swing_high - swing_low
        fib_382 = next(l for l in levels if l.label == "Fib 38.2%")
        # Retracement from high: high - range * ratio
        expected = swing_high - rng * 0.382
        assert abs(fib_382.price - expected) < 0.01

    def test_labels_correct(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        labels = {l.label for l in levels}
        assert labels == {"Fib 23.6%", "Fib 38.2%", "Fib 50%", "Fib 61.8%", "Fib 78.6%"}

    def test_insufficient_data_returns_empty(self):
        short = pd.DataFrame({
            "open": [100.0] * 5, "high": [105.0] * 5,
            "low": [95.0] * 5, "close": [102.0] * 5,
            "volume": [1000] * 5,
        }, index=pd.date_range("2026-01-01", periods=5, freq="B"))
        levels = self.method.compute_levels({"daily": short})
        assert len(levels) == 0
```

**Step 2: Implement**

```python
from __future__ import annotations

import pandas as pd

from confluence_engine.methods.registry import register_method
from confluence_engine.models import Level

FIB_RATIOS = [
    (0.236, "Fib 23.6%"),
    (0.382, "Fib 38.2%"),
    (0.500, "Fib 50%"),
    (0.618, "Fib 61.8%"),
    (0.786, "Fib 78.6%"),
]


@register_method("fibonacci")
class FibonacciRetracements:
    """Fibonacci retracement levels from swing high/low."""

    name = "fibonacci"

    def __init__(self, config: dict):
        self.family = config.get("family", "fibonacci")
        self.base_weight = config.get("base_weight", 1.1)
        self.timeframes = config.get("timeframes", ["daily", "weekly"])
        self.lookback = config.get("lookback", 50)

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or len(df) < self.lookback:
                continue

            window = df.iloc[-self.lookback:]
            swing_high = float(window["high"].max())
            swing_low = float(window["low"].min())
            rng = swing_high - swing_low
            current_close = float(df["close"].iloc[-1])
            date_str = str(df.index[-1].date())

            if rng < 0.01:
                continue

            for ratio, label in FIB_RATIOS:
                price = swing_high - rng * ratio
                direction = "support" if price < current_close else "resistance"
                levels.append(Level(
                    price=round(price, 2), method=self.name, label=label,
                    timeframe=tf, direction=direction,
                    temporal_origin=date_str, base_weight=self.base_weight,
                ))
        return levels
```

**Step 3: Register, config, weight**

Registry: `from confluence_engine.methods import fibonacci`
methods.yaml:
```yaml
fibonacci:
  enabled: true
  base_weight: 1.1
  family: fibonacci
  timeframes: [daily, weekly]
  lookback: 50
```
weights.json: `"fibonacci": 1.1`

**Step 4: Run tests, commit**

```
git commit -m "feat: add Fibonacci Retracements method (5 levels from swing H/L)"
```

---

### Task 7: Volume Profile

**Files:**
- Create: `src/confluence_engine/methods/volume_profile.py`
- Create: `tests/test_methods/test_volume_profile.py`
- Modify: `src/confluence_engine/methods/registry.py`
- Modify: `config/methods.yaml`
- Modify: `config/weights.json`

**Step 1: Write tests**

```python
import pandas as pd
import numpy as np
import pytest

from confluence_engine.methods.volume_profile import VolumeProfile


@pytest.fixture
def intraday_ohlcv_for_vp() -> pd.DataFrame:
    """Synthetic intraday bars for volume profile computation."""
    np.random.seed(123)
    n = 78
    base = 6830.0
    prices = base + np.cumsum(np.random.randn(n) * 2)
    volumes = np.random.randint(500, 5000, n)
    return pd.DataFrame({
        "open": prices,
        "high": prices + np.abs(np.random.randn(n) * 3),
        "low": prices - np.abs(np.random.randn(n) * 3),
        "close": prices + np.random.randn(n) * 1,
        "volume": volumes,
    }, index=pd.date_range("2026-03-07 09:30", periods=n, freq="5min"))


class TestVolumeProfile:
    def setup_method(self):
        self.method = VolumeProfile(config={
            "base_weight": 1.3,
            "family": "volume",
            "timeframes": ["intraday", "daily"],
            "lookback": 30,
            "value_area_pct": 0.7,
        })

    def test_produces_3_levels_from_intraday(self, intraday_ohlcv_for_vp):
        ohlcv = {"intraday": intraday_ohlcv_for_vp}
        levels = self.method.compute_levels(ohlcv)
        assert len(levels) == 3  # POC, VAH, VAL

    def test_poc_label(self, intraday_ohlcv_for_vp):
        ohlcv = {"intraday": intraday_ohlcv_for_vp}
        levels = self.method.compute_levels(ohlcv)
        poc = next(l for l in levels if l.label == "POC")
        assert poc.direction == "neutral"

    def test_vah_above_val(self, intraday_ohlcv_for_vp):
        ohlcv = {"intraday": intraday_ohlcv_for_vp}
        levels = self.method.compute_levels(ohlcv)
        vah = next(l for l in levels if l.label == "VAH")
        val = next(l for l in levels if l.label == "VAL")
        assert vah.price > val.price
        assert vah.direction == "resistance"
        assert val.direction == "support"

    def test_falls_back_to_daily(self, extended_ohlcv_dict):
        levels = self.method.compute_levels(extended_ohlcv_dict)
        assert len(levels) == 3
        assert all(l.timeframe == "daily" for l in levels)

    def test_insufficient_data_returns_empty(self):
        short = pd.DataFrame({
            "open": [100.0] * 3, "high": [105.0] * 3,
            "low": [95.0] * 3, "close": [102.0] * 3,
            "volume": [1000] * 3,
        }, index=pd.date_range("2026-01-01", periods=3, freq="B"))
        levels = self.method.compute_levels({"daily": short})
        assert len(levels) == 0
```

**Step 2: Implement**

```python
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
```

**Step 3: Register, config, weight**

Registry: `from confluence_engine.methods import volume_profile`
methods.yaml:
```yaml
volume_profile:
  enabled: true
  base_weight: 1.3
  family: volume
  timeframes: [intraday, daily]
  lookback: 30
  value_area_pct: 0.7
```
weights.json: `"volume_profile": 1.3`

**Step 4: Run tests, commit**

```
git commit -m "feat: add Volume Profile method (POC + VAH/VAL with daily fallback)"
```

---

### Task 8: Update Integration Test and Final Verification

**Files:**
- Modify: `tests/test_integration.py`

**Step 1: Read and update integration test**

The integration test validates the full pipeline. With 10 methods now enabled, it should produce more zones with higher confluence scores. Update assertions to reflect 10 active methods.

**Step 2: Run full test suite**

Run: `uv run pytest -m "not live" -v`
Expected: All tests pass (60 original + ~31 new method tests = ~91 tests)

**Step 3: Run frontend build**

Run: `cd frontend && npm run build`
Expected: Build succeeds (no frontend changes needed)

**Step 4: Commit any integration test updates**

```
git commit -m "test: update integration test for 10-method suite"
```

---

### Batch Guidance

- **Batch 1 (Tasks 1-3):** Fixture data + Bollinger + Keltner — establishes the envelope pattern
- **Batch 2 (Tasks 4-5):** ATR Envelopes + MA Cluster — completes non-volume methods
- **Batch 3 (Tasks 6-7):** Fibonacci + Volume Profile — the two most complex methods
- **Batch 4 (Task 8):** Integration test + final verification
