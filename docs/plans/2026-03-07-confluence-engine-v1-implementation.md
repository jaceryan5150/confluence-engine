# Confluence Engine v1 MVP Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a vertical-slice MVP — 4 methods (Camarilla, Standard Pivots, Prior Session, VWAP Bands) through the full stack (compute, cluster, score, API, dashboard) for ES/NQ futures zone scoring.

**Architecture:** Plain Python library with Pydantic models, config-driven method registry, DuckDB cache, FastAPI REST API, React + lightweight-charts dashboard. No actors, no message bus — batch pipeline called via REST.

**Tech Stack:** Python 3.12, uv, DuckDB, yfinance, alpaca-py, pandas, pandas-ta, scipy, pydantic, FastAPI, React 18, Vite, lightweight-charts, shadcn/ui, Tailwind, Zustand

**Design Doc:** `docs/plans/2026-03-07-confluence-engine-v1-design.md`

---

## Task 1: Project Scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `.env.example`
- Create: `CLAUDE.md`
- Create: `src/confluence_engine/__init__.py`
- Create: `tests/__init__.py`
- Create: `config/methods.yaml`
- Create: `config/symbols.yaml`
- Create: `config/weights.json`

**Step 1: Initialize uv project with src layout**

```bash
cd /home/jryan/projects/personal/confluence-engine
uv init --lib --python 3.12
```

Then replace `pyproject.toml` with:

```toml
[project]
name = "confluence-engine"
version = "0.1.0"
description = "Multi-method price level aggregation for high-probability S/R zones"
readme = "README.md"
license = "MIT"
requires-python = ">=3.12"
dependencies = [
    "pydantic>=2.5.0",
    "pandas>=2.1.0",
    "numpy>=1.26.0",
    "scipy>=1.12.0",
    "pandas-ta>=0.3.14",
    "pyyaml>=6.0",
    "duckdb>=0.10.0",
    "yfinance>=0.2.36",
    "alpaca-py>=0.21.0",
    "fastapi>=0.109.0",
    "uvicorn[standard]>=0.27.0",
    "python-dotenv>=1.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.23.0",
    "httpx>=0.27.0",
    "ruff>=0.3.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/confluence_engine"]

[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"

[tool.ruff]
target-version = "py312"
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I", "N", "W"]
```

**Step 2: Create .gitignore**

```gitignore
# Python
__pycache__/
*.py[cod]
*.egg-info/
dist/
build/
.venv/

# Environment
.env

# DuckDB
*.duckdb
*.duckdb.wal

# IDE
.vscode/
.idea/

# OS
.DS_Store
Thumbs.db

# Node (frontend)
frontend/node_modules/
frontend/dist/
```

**Step 3: Create .env.example**

```env
# Alpaca API (free paper trading account)
# Get yours at https://app.alpaca.markets/signup
ALPACA_API_KEY=
ALPACA_SECRET_KEY=
ALPACA_BASE_URL=https://paper-api.alpaca.markets

# DuckDB (defaults to local file)
DUCKDB_PATH=data/confluence.duckdb
```

**Step 4: Create CLAUDE.md**

```markdown
# Confluence Engine

## What This Is
Multi-method price level aggregation system for futures trading.
Computes levels from multiple technical methods, clusters them into zones,
scores by confluence density. Open-core, MIT licensed.

## Tech Stack
- Python 3.12, managed by uv
- DuckDB for local analytical storage
- FastAPI for REST API
- React + Vite + lightweight-charts for dashboard

## Commands
- `uv sync` — install dependencies
- `uv run pytest` — run tests
- `uv run pytest tests/test_methods/ -v` — run method tests
- `uv run uvicorn confluence_engine.api.app:create_app --factory --reload` — start API
- `cd frontend && npm run dev` — start frontend dev server
- `uv run ruff check src/` — lint
- `uv run ruff format src/` — format

## Architecture
- `src/confluence_engine/models.py` — Pydantic data models (Level, Zone, ScoredZone)
- `src/confluence_engine/methods/` — Each method implements compute_levels() -> list[Level]
- `src/confluence_engine/engine/` — Pipeline: fetch -> compute -> cluster -> score
- `src/confluence_engine/api/` — FastAPI REST endpoints
- `config/` — YAML method configs + JSON live weights

## Conventions
- Method classes implement the Method protocol from `methods/base.py`
- All methods return list[Level] with complete metadata
- Tests use fixture OHLCV data, not live API calls
- Config-driven: add methods by creating class + adding to methods.yaml
```

**Step 5: Create config files**

`config/methods.yaml`:
```yaml
standard_pivots:
  enabled: true
  base_weight: 1.0
  family: pivot
  timeframes: [daily, weekly, monthly]

camarilla:
  enabled: true
  base_weight: 1.2
  family: pivot
  timeframes: [daily, weekly]

prior_session:
  enabled: true
  base_weight: 1.0
  family: session
  timeframes: [daily]
  sessions: [prior_day, prior_week, prior_month]

vwap_bands:
  enabled: true
  base_weight: 1.3
  family: volume
  timeframes: [intraday]
  std_devs: [1, 2, 3]
```

`config/symbols.yaml`:
```yaml
symbols:
  - symbol: ES=F
    name: E-mini S&P 500
    intraday: true
  - symbol: NQ=F
    name: E-mini Nasdaq 100
    intraday: true
```

`config/weights.json`:
```json
{
  "_meta": {
    "last_updated": null,
    "sessions_trained": 0
  },
  "standard_pivots": 1.0,
  "camarilla": 1.2,
  "prior_session": 1.0,
  "vwap_bands": 1.3
}
```

**Step 6: Create package init**

`src/confluence_engine/__init__.py`:
```python
"""Confluence Engine — multi-method price level aggregation."""

__version__ = "0.1.0"
```

`tests/__init__.py`: empty file

**Step 7: Install dependencies and verify**

```bash
uv sync --all-extras
uv run python -c "import confluence_engine; print(confluence_engine.__version__)"
```

Expected: `0.1.0`

**Step 8: Commit**

```bash
git add -A
git commit -m "feat: scaffold project with uv, configs, and package structure

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 2: Pydantic Data Models

**Files:**
- Create: `src/confluence_engine/models.py`
- Create: `tests/test_models.py`

**Step 1: Write failing tests**

```python
# tests/test_models.py
import pytest
from confluence_engine.models import Level, Zone, ScoredZone


class TestLevel:
    def test_create_level(self):
        level = Level(
            price=6850.0,
            method="camarilla",
            label="H3",
            timeframe="daily",
            direction="resistance",
            temporal_origin="2026-03-07",
            weight=1.2,
        )
        assert level.price == 6850.0
        assert level.method == "camarilla"
        assert level.direction == "resistance"

    def test_level_rejects_invalid_direction(self):
        with pytest.raises(ValueError):
            Level(
                price=6850.0,
                method="camarilla",
                label="H3",
                timeframe="daily",
                direction="sideways",
                temporal_origin="2026-03-07",
                weight=1.2,
            )


class TestZone:
    def test_create_zone_from_levels(self):
        levels = [
            Level(
                price=6850.0, method="camarilla", label="H3",
                timeframe="daily", direction="resistance",
                temporal_origin="2026-03-07", weight=1.2,
            ),
            Level(
                price=6852.0, method="standard_pivots", label="R1",
                timeframe="weekly", direction="resistance",
                temporal_origin="2026-03-07", weight=1.0,
            ),
        ]
        zone = Zone(
            center_price=6850.9,
            width=3.5,
            levels=levels,
            method_count=2,
            methods=["camarilla", "standard_pivots"],
            timeframes=["daily", "weekly"],
        )
        assert zone.method_count == 2
        assert len(zone.levels) == 2

    def test_zone_requires_at_least_one_level(self):
        with pytest.raises(ValueError):
            Zone(
                center_price=6850.0,
                width=3.5,
                levels=[],
                method_count=0,
                methods=[],
                timeframes=[],
            )


class TestScoredZone:
    def test_grade_assignment(self):
        level = Level(
            price=6850.0, method="camarilla", label="H3",
            timeframe="daily", direction="resistance",
            temporal_origin="2026-03-07", weight=1.2,
        )
        zone = Zone(
            center_price=6850.0, width=3.5, levels=[level],
            method_count=1, methods=["camarilla"], timeframes=["daily"],
        )
        scored = ScoredZone(
            zone=zone, score=9.2, grade="A",
            method_diversity=1.0, timeframe_weight=2.0, freshness=0.5,
        )
        assert scored.grade == "A"
        assert scored.score == 9.2
```

**Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_models.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'confluence_engine.models'`

**Step 3: Implement models**

```python
# src/confluence_engine/models.py
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, field_validator


class Level(BaseModel):
    """A single price level produced by a method."""

    price: float
    method: str
    label: str
    timeframe: str
    direction: Literal["support", "resistance", "neutral"]
    temporal_origin: str
    weight: float


class Zone(BaseModel):
    """A cluster of nearby levels from multiple methods."""

    center_price: float
    width: float
    levels: list[Level]
    method_count: int
    methods: list[str]
    timeframes: list[str]

    @field_validator("levels")
    @classmethod
    def levels_not_empty(cls, v: list[Level]) -> list[Level]:
        if len(v) == 0:
            raise ValueError("Zone must contain at least one level")
        return v


class ScoredZone(BaseModel):
    """A zone with confluence score and grade."""

    zone: Zone
    score: float
    grade: Literal["A", "B", "C"]
    method_diversity: float
    timeframe_weight: float
    freshness: float
```

**Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/test_models.py -v
```

Expected: 4 passed

**Step 5: Commit**

```bash
git add src/confluence_engine/models.py tests/test_models.py
git commit -m "feat: add Pydantic data models (Level, Zone, ScoredZone)

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 3: Method Base Protocol + Registry

**Files:**
- Create: `src/confluence_engine/methods/__init__.py`
- Create: `src/confluence_engine/methods/base.py`
- Create: `src/confluence_engine/methods/registry.py`
- Create: `tests/test_methods/__init__.py`
- Create: `tests/test_methods/test_registry.py`
- Create: `tests/conftest.py`

**Step 1: Write failing tests**

```python
# tests/conftest.py
import pandas as pd
import pytest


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
```

```python
# tests/test_methods/__init__.py
```

```python
# tests/test_methods/test_registry.py
import pytest
from confluence_engine.methods.registry import MethodRegistry


class TestMethodRegistry:
    def test_load_from_config(self, tmp_path):
        config = tmp_path / "methods.yaml"
        config.write_text("""
standard_pivots:
  enabled: true
  base_weight: 1.0
  family: pivot
  timeframes: [daily, weekly]

camarilla:
  enabled: false
  base_weight: 1.2
  family: pivot
  timeframes: [daily]
""")
        registry = MethodRegistry(config_path=str(config))
        enabled = registry.get_enabled_methods()
        assert len(enabled) == 1
        assert enabled[0].name == "standard_pivots"

    def test_registry_returns_empty_if_none_enabled(self, tmp_path):
        config = tmp_path / "methods.yaml"
        config.write_text("""
standard_pivots:
  enabled: false
  base_weight: 1.0
  family: pivot
  timeframes: [daily]
""")
        registry = MethodRegistry(config_path=str(config))
        assert len(registry.get_enabled_methods()) == 0
```

**Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_methods/test_registry.py -v
```

Expected: FAIL

**Step 3: Implement base protocol and registry**

```python
# src/confluence_engine/methods/__init__.py
```

```python
# src/confluence_engine/methods/base.py
from __future__ import annotations

from typing import Protocol, runtime_checkable

import pandas as pd

from confluence_engine.models import Level


@runtime_checkable
class Method(Protocol):
    """Protocol all level computation methods must implement."""

    name: str
    family: str

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]: ...
```

```python
# src/confluence_engine/methods/registry.py
from __future__ import annotations

import yaml

from confluence_engine.methods.base import Method


# Import map — method name -> class
_METHOD_CLASSES: dict[str, type] = {}


def register_method(name: str):
    """Decorator to register a method class."""
    def decorator(cls):
        _METHOD_CLASSES[name] = cls
        return cls
    return decorator


class MethodRegistry:
    """Config-driven method discovery and instantiation."""

    def __init__(self, config_path: str = "config/methods.yaml"):
        with open(config_path) as f:
            self._config = yaml.safe_load(f) or {}
        self._methods: list[Method] = []
        self._load()

    def _load(self):
        # Import all method modules to trigger registration
        from confluence_engine.methods import (  # noqa: F401
            standard_pivots,
            camarilla,
            prior_session,
            vwap_bands,
        )

        for method_name, cfg in self._config.items():
            if not cfg.get("enabled", True):
                continue
            cls = _METHOD_CLASSES.get(method_name)
            if cls is None:
                continue
            self._methods.append(cls(config=cfg))

    def get_enabled_methods(self) -> list[Method]:
        return list(self._methods)
```

**Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/test_methods/test_registry.py -v
```

Expected: 2 passed (the imports in registry._load() will fail gracefully for this test since we use tmp_path config with only known method names — we need a small adjustment: make the imports conditional. Update `_load` to catch ImportError and only import what exists. OR simpler: move the import to module level with a try/except. Best approach: make the registry test use a mock method.)

**Note to implementer:** The registry test uses a tmp_path config, so the import in `_load()` of actual method modules will fail because they don't exist yet. Two options:
1. Make `_load()` import lazily with try/except (preferred — graceful degradation aligns with design)
2. Create stub method files first

Choose option 1: wrap the import block in try/except ImportError and log a warning. This also supports the open-core plugin model where not all methods may be installed.

**Step 5: Commit**

```bash
git add src/confluence_engine/methods/ tests/test_methods/ tests/conftest.py
git commit -m "feat: add Method protocol and config-driven registry

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 4: Standard Pivots Method

**Files:**
- Create: `src/confluence_engine/methods/standard_pivots.py`
- Create: `tests/test_methods/test_standard_pivots.py`

**Step 1: Write failing tests**

Standard pivot formulas are well-known:
- PP = (H + L + C) / 3
- R1 = 2*PP - L, S1 = 2*PP - H
- R2 = PP + (H - L), S2 = PP - (H - L)
- R3 = H + 2*(PP - L), S3 = L - 2*(H - PP)

```python
# tests/test_methods/test_standard_pivots.py
import pytest
from confluence_engine.methods.standard_pivots import StandardPivots
from confluence_engine.models import Level


class TestStandardPivots:
    def setup_method(self):
        self.method = StandardPivots(config={
            "base_weight": 1.0,
            "family": "pivot",
            "timeframes": ["daily", "weekly", "monthly"],
        })

    def test_daily_pivot_levels(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        daily_levels = [l for l in levels if l.timeframe == "daily"]

        # Using last daily bar: H=6855, L=6805, C=6840
        pp = (6855 + 6805 + 6840) / 3  # 6833.33
        r1 = 2 * pp - 6805              # 6861.67
        s1 = 2 * pp - 6855              # 6811.67

        pp_level = next(l for l in daily_levels if l.label == "PP")
        assert abs(pp_level.price - pp) < 0.01

        r1_level = next(l for l in daily_levels if l.label == "R1")
        assert abs(r1_level.price - r1) < 0.01

        s1_level = next(l for l in daily_levels if l.label == "S1")
        assert abs(s1_level.price - s1) < 0.01

    def test_produces_7_levels_per_timeframe(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        daily_levels = [l for l in levels if l.timeframe == "daily"]
        # PP, R1, R2, R3, S1, S2, S3 = 7 levels
        assert len(daily_levels) == 7

    def test_all_levels_have_correct_metadata(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        for level in levels:
            assert level.method == "standard_pivots"
            assert level.weight == 1.0
            assert isinstance(level, Level)

    def test_multi_timeframe_output(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        timeframes = {l.timeframe for l in levels}
        assert "daily" in timeframes
        assert "weekly" in timeframes
        assert "monthly" in timeframes

    def test_resistance_and_support_directions(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        daily_levels = [l for l in levels if l.timeframe == "daily"]
        r_levels = [l for l in daily_levels if l.direction == "resistance"]
        s_levels = [l for l in daily_levels if l.direction == "support"]
        n_levels = [l for l in daily_levels if l.direction == "neutral"]
        assert len(r_levels) == 3  # R1, R2, R3
        assert len(s_levels) == 3  # S1, S2, S3
        assert len(n_levels) == 1  # PP
```

**Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_methods/test_standard_pivots.py -v
```

Expected: FAIL

**Step 3: Implement Standard Pivots**

```python
# src/confluence_engine/methods/standard_pivots.py
from __future__ import annotations

import pandas as pd

from confluence_engine.models import Level
from confluence_engine.methods.registry import register_method


@register_method("standard_pivots")
class StandardPivots:
    """Classic floor trader pivot points: PP, R1-R3, S1-S3."""

    name = "standard_pivots"

    def __init__(self, config: dict):
        self.family = config.get("family", "pivot")
        self.weight = config.get("base_weight", 1.0)
        self.timeframes = config.get("timeframes", ["daily"])

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or df.empty:
                continue
            row = df.iloc[-1]
            h, l, c = float(row["high"]), float(row["low"]), float(row["close"])
            date_str = str(df.index[-1].date())
            levels.extend(self._compute(h, l, c, tf, date_str))
        return levels

    def _compute(self, h: float, l: float, c: float, tf: str, date: str) -> list[Level]:
        pp = (h + l + c) / 3
        r1 = 2 * pp - l
        s1 = 2 * pp - h
        r2 = pp + (h - l)
        s2 = pp - (h - l)
        r3 = h + 2 * (pp - l)
        s3 = l - 2 * (h - pp)

        def make(price: float, label: str, direction: str) -> Level:
            return Level(
                price=round(price, 2),
                method=self.name,
                label=label,
                timeframe=tf,
                direction=direction,
                temporal_origin=date,
                weight=self.weight,
            )

        return [
            make(pp, "PP", "neutral"),
            make(r1, "R1", "resistance"),
            make(r2, "R2", "resistance"),
            make(r3, "R3", "resistance"),
            make(s1, "S1", "support"),
            make(s2, "S2", "support"),
            make(s3, "S3", "support"),
        ]
```

**Step 4: Run tests**

```bash
uv run pytest tests/test_methods/test_standard_pivots.py -v
```

Expected: 5 passed

**Step 5: Commit**

```bash
git add src/confluence_engine/methods/standard_pivots.py tests/test_methods/test_standard_pivots.py
git commit -m "feat: implement Standard Pivots method (PP, R1-R3, S1-S3)

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 5: Camarilla Pivots Method

**Files:**
- Create: `src/confluence_engine/methods/camarilla.py`
- Create: `tests/test_methods/test_camarilla.py`

**Step 1: Write failing tests**

Camarilla formulas:
- H4 = C + (H-L) * 1.1/2, L4 = C - (H-L) * 1.1/2
- H3 = C + (H-L) * 1.1/4, L3 = C - (H-L) * 1.1/4
- H2 = C + (H-L) * 1.1/6, L2 = C - (H-L) * 1.1/6
- H1 = C + (H-L) * 1.1/12, L1 = C - (H-L) * 1.1/12

```python
# tests/test_methods/test_camarilla.py
import pytest
from confluence_engine.methods.camarilla import Camarilla
from confluence_engine.models import Level


class TestCamarilla:
    def setup_method(self):
        self.method = Camarilla(config={
            "base_weight": 1.2,
            "family": "pivot",
            "timeframes": ["daily", "weekly"],
        })

    def test_daily_camarilla_levels(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]

        # Last daily bar: H=6855, L=6805, C=6840
        h, l, c = 6855.0, 6805.0, 6840.0
        rng = h - l  # 50

        h3 = c + rng * 1.1 / 4   # 6840 + 13.75 = 6853.75
        l3 = c - rng * 1.1 / 4   # 6840 - 13.75 = 6826.25
        h4 = c + rng * 1.1 / 2   # 6840 + 27.5 = 6867.5
        l4 = c - rng * 1.1 / 2   # 6840 - 27.5 = 6812.5

        h3_level = next(l for l in daily if l.label == "H3")
        assert abs(h3_level.price - h3) < 0.01

        l3_level = next(l for l in daily if l.label == "L3")
        assert abs(l3_level.price - l3) < 0.01

        h4_level = next(l for l in daily if l.label == "H4")
        assert abs(h4_level.price - h4) < 0.01

        l4_level = next(l for l in daily if l.label == "L4")
        assert abs(l4_level.price - l4) < 0.01

    def test_produces_8_levels_per_timeframe(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]
        # H1-H4, L1-L4 = 8 levels
        assert len(daily) == 8

    def test_h_levels_are_resistance(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]
        h_levels = [l for l in daily if l.label.startswith("H")]
        assert all(l.direction == "resistance" for l in h_levels)

    def test_l_levels_are_support(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]
        l_levels = [l for l in daily if l.label.startswith("L")]
        assert all(l.direction == "support" for l in l_levels)

    def test_weight_from_config(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        assert all(l.weight == 1.2 for l in levels)
```

**Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_methods/test_camarilla.py -v
```

**Step 3: Implement Camarilla**

```python
# src/confluence_engine/methods/camarilla.py
from __future__ import annotations

import pandas as pd

from confluence_engine.models import Level
from confluence_engine.methods.registry import register_method


@register_method("camarilla")
class Camarilla:
    """Camarilla pivot points: H1-H4, L1-L4. Likely closest to QuantPivots."""

    name = "camarilla"

    def __init__(self, config: dict):
        self.family = config.get("family", "pivot")
        self.weight = config.get("base_weight", 1.2)
        self.timeframes = config.get("timeframes", ["daily"])

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or df.empty:
                continue
            row = df.iloc[-1]
            h, l, c = float(row["high"]), float(row["low"]), float(row["close"])
            date_str = str(df.index[-1].date())
            levels.extend(self._compute(h, l, c, tf, date_str))
        return levels

    def _compute(self, h: float, l: float, c: float, tf: str, date: str) -> list[Level]:
        rng = h - l

        def make(price: float, label: str, direction: str) -> Level:
            return Level(
                price=round(price, 2),
                method=self.name,
                label=label,
                timeframe=tf,
                direction=direction,
                temporal_origin=date,
                weight=self.weight,
            )

        return [
            make(c + rng * 1.1 / 12, "H1", "resistance"),
            make(c + rng * 1.1 / 6,  "H2", "resistance"),
            make(c + rng * 1.1 / 4,  "H3", "resistance"),
            make(c + rng * 1.1 / 2,  "H4", "resistance"),
            make(c - rng * 1.1 / 12, "L1", "support"),
            make(c - rng * 1.1 / 6,  "L2", "support"),
            make(c - rng * 1.1 / 4,  "L3", "support"),
            make(c - rng * 1.1 / 2,  "L4", "support"),
        ]
```

**Step 4: Run tests**

```bash
uv run pytest tests/test_methods/test_camarilla.py -v
```

Expected: 5 passed

**Step 5: Commit**

```bash
git add src/confluence_engine/methods/camarilla.py tests/test_methods/test_camarilla.py
git commit -m "feat: implement Camarilla pivots (H1-H4, L1-L4)

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 6: Prior Session Levels Method

**Files:**
- Create: `src/confluence_engine/methods/prior_session.py`
- Create: `tests/test_methods/test_prior_session.py`

**Step 1: Write failing tests**

Prior session levels are mechanical — previous day/week/month high, low, close.

```python
# tests/test_methods/test_prior_session.py
import pytest
from confluence_engine.methods.prior_session import PriorSession
from confluence_engine.models import Level


class TestPriorSession:
    def setup_method(self):
        self.method = PriorSession(config={
            "base_weight": 1.0,
            "family": "session",
            "timeframes": ["daily"],
            "sessions": ["prior_day", "prior_week", "prior_month"],
        })

    def test_prior_day_levels(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        pd_levels = [l for l in levels if l.label.startswith("PD")]

        # Second-to-last daily bar: H=6860, L=6810, C=6825
        pdh = next(l for l in pd_levels if l.label == "PDH")
        pdl = next(l for l in pd_levels if l.label == "PDL")
        pdc = next(l for l in pd_levels if l.label == "PDC")

        assert pdh.price == 6860.0
        assert pdl.price == 6810.0
        assert pdc.price == 6825.0

    def test_prior_week_levels(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        pw_levels = [l for l in levels if l.label.startswith("PW")]

        # Last weekly bar (we use second-to-last if available, else last)
        # weekly fixture has 2 bars, prior week: H=6860, L=6750, C=6820
        pwh = next(l for l in pw_levels if l.label == "PWH")
        pwl = next(l for l in pw_levels if l.label == "PWL")

        assert pwh.price == 6860.0
        assert pwl.price == 6750.0

    def test_produces_correct_level_count(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        # prior_day: 3 (PDH, PDL, PDC)
        # prior_week: 3 (PWH, PWL, PWC)
        # prior_month: 3 (PMH, PML, PMC)
        assert len(levels) == 9

    def test_directions_correct(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        highs = [l for l in levels if l.label.endswith("H")]
        lows = [l for l in levels if l.label.endswith("L")]
        closes = [l for l in levels if l.label.endswith("C")]
        assert all(l.direction == "resistance" for l in highs)
        assert all(l.direction == "support" for l in lows)
        assert all(l.direction == "neutral" for l in closes)
```

**Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_methods/test_prior_session.py -v
```

**Step 3: Implement Prior Session**

```python
# src/confluence_engine/methods/prior_session.py
from __future__ import annotations

import pandas as pd

from confluence_engine.models import Level
from confluence_engine.methods.registry import register_method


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
        self.weight = config.get("base_weight", 1.0)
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
                    # Use the only bar available
                    row = df.iloc[0]
                    date_str = str(df.index[0].date())
                else:
                    continue
            else:
                row = df.iloc[-2]
                date_str = str(df.index[-2].date())

            h, l, c = float(row["high"]), float(row["low"]), float(row["close"])

            def make(price: float, label: str, direction: str) -> Level:
                return Level(
                    price=round(price, 2),
                    method=self.name,
                    label=label,
                    timeframe=tf_key,
                    direction=direction,
                    temporal_origin=date_str,
                    weight=self.weight,
                )

            levels.extend([
                make(h, f"{prefix}H", "resistance"),
                make(l, f"{prefix}L", "support"),
                make(c, f"{prefix}C", "neutral"),
            ])
        return levels
```

**Step 4: Run tests**

```bash
uv run pytest tests/test_methods/test_prior_session.py -v
```

Expected: 4 passed

**Step 5: Commit**

```bash
git add src/confluence_engine/methods/prior_session.py tests/test_methods/test_prior_session.py
git commit -m "feat: implement Prior Session levels (PDH/L/C, PWH/L/C, PMH/L/C)

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 7: VWAP Bands Method

**Files:**
- Create: `src/confluence_engine/methods/vwap_bands.py`
- Create: `tests/test_methods/test_vwap_bands.py`

**Step 1: Write failing tests**

VWAP = cumulative(price * volume) / cumulative(volume). Bands at +/- N standard deviations. For daily bars, we compute anchored VWAP over the lookback window. With intraday data from Alpaca, this becomes true session VWAP.

```python
# tests/test_methods/test_vwap_bands.py
import pandas as pd
import numpy as np
import pytest
from confluence_engine.methods.vwap_bands import VWAPBands
from confluence_engine.models import Level


@pytest.fixture
def intraday_ohlcv() -> pd.DataFrame:
    """Synthetic 5-min bars for VWAP computation."""
    np.random.seed(42)
    n = 78  # ~6.5 hour session at 5min bars
    base_price = 6830.0
    prices = base_price + np.cumsum(np.random.randn(n) * 2)
    volumes = np.random.randint(500, 5000, n)

    return pd.DataFrame({
        "open": prices,
        "high": prices + np.abs(np.random.randn(n) * 3),
        "low": prices - np.abs(np.random.randn(n) * 3),
        "close": prices + np.random.randn(n) * 1,
        "volume": volumes,
    }, index=pd.date_range("2026-03-07 09:30", periods=n, freq="5min"))


class TestVWAPBands:
    def setup_method(self):
        self.method = VWAPBands(config={
            "base_weight": 1.3,
            "family": "volume",
            "timeframes": ["intraday"],
            "std_devs": [1, 2, 3],
        })

    def test_produces_7_levels(self, intraday_ohlcv):
        ohlcv = {"intraday": intraday_ohlcv}
        levels = self.method.compute_levels(ohlcv)
        # VWAP, +1s, +2s, +3s, -1s, -2s, -3s = 7 levels
        assert len(levels) == 7

    def test_vwap_is_volume_weighted(self, intraday_ohlcv):
        ohlcv = {"intraday": intraday_ohlcv}
        levels = self.method.compute_levels(ohlcv)
        vwap_level = next(l for l in levels if l.label == "VWAP")

        # Manual VWAP calculation
        typical = (
            intraday_ohlcv["high"] + intraday_ohlcv["low"] + intraday_ohlcv["close"]
        ) / 3
        vwap = (typical * intraday_ohlcv["volume"]).sum() / intraday_ohlcv["volume"].sum()

        assert abs(vwap_level.price - vwap) < 0.01

    def test_bands_are_symmetric(self, intraday_ohlcv):
        ohlcv = {"intraday": intraday_ohlcv}
        levels = self.method.compute_levels(ohlcv)
        vwap = next(l for l in levels if l.label == "VWAP").price
        plus1 = next(l for l in levels if l.label == "VWAP+1σ").price
        minus1 = next(l for l in levels if l.label == "VWAP-1σ").price

        assert abs((plus1 - vwap) - (vwap - minus1)) < 0.01

    def test_upper_bands_are_resistance(self, intraday_ohlcv):
        ohlcv = {"intraday": intraday_ohlcv}
        levels = self.method.compute_levels(ohlcv)
        upper = [l for l in levels if "+" in l.label]
        assert all(l.direction == "resistance" for l in upper)

    def test_lower_bands_are_support(self, intraday_ohlcv):
        ohlcv = {"intraday": intraday_ohlcv}
        levels = self.method.compute_levels(ohlcv)
        lower = [l for l in levels if "-" in l.label]
        assert all(l.direction == "support" for l in lower)
```

**Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_methods/test_vwap_bands.py -v
```

**Step 3: Implement VWAP Bands**

```python
# src/confluence_engine/methods/vwap_bands.py
from __future__ import annotations

import numpy as np
import pandas as pd

from confluence_engine.models import Level
from confluence_engine.methods.registry import register_method


@register_method("vwap_bands")
class VWAPBands:
    """VWAP with standard deviation bands. Uses intraday data for accuracy."""

    name = "vwap_bands"

    def __init__(self, config: dict):
        self.family = config.get("family", "volume")
        self.weight = config.get("base_weight", 1.3)
        self.timeframes = config.get("timeframes", ["intraday"])
        self.std_devs = config.get("std_devs", [1, 2, 3])

    def compute_levels(self, ohlcv: dict[str, pd.DataFrame]) -> list[Level]:
        levels = []
        for tf in self.timeframes:
            df = ohlcv.get(tf)
            if df is None or df.empty:
                continue

            typical = (df["high"] + df["low"] + df["close"]) / 3
            cum_vol = df["volume"].cumsum()
            cum_tp_vol = (typical * df["volume"]).cumsum()

            vwap = float(cum_tp_vol.iloc[-1] / cum_vol.iloc[-1])

            # Standard deviation of typical price from VWAP, volume-weighted
            variance = ((typical - vwap) ** 2 * df["volume"]).cumsum() / cum_vol
            std = float(np.sqrt(variance.iloc[-1]))

            date_str = str(df.index[-1].date())

            levels.append(Level(
                price=round(vwap, 2),
                method=self.name,
                label="VWAP",
                timeframe=tf,
                direction="neutral",
                temporal_origin=date_str,
                weight=self.weight,
            ))

            for n in self.std_devs:
                levels.append(Level(
                    price=round(vwap + n * std, 2),
                    method=self.name,
                    label=f"VWAP+{n}σ",
                    timeframe=tf,
                    direction="resistance",
                    temporal_origin=date_str,
                    weight=self.weight,
                ))
                levels.append(Level(
                    price=round(vwap - n * std, 2),
                    method=self.name,
                    label=f"VWAP-{n}σ",
                    timeframe=tf,
                    direction="support",
                    temporal_origin=date_str,
                    weight=self.weight,
                ))

        return levels
```

**Step 4: Run tests**

```bash
uv run pytest tests/test_methods/test_vwap_bands.py -v
```

Expected: 5 passed

**Step 5: Commit**

```bash
git add src/confluence_engine/methods/vwap_bands.py tests/test_methods/test_vwap_bands.py
git commit -m "feat: implement VWAP Bands with std dev levels

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 8: Zone Clusterer

**Files:**
- Create: `src/confluence_engine/engine/__init__.py`
- Create: `src/confluence_engine/engine/clusterer.py`
- Create: `tests/test_clusterer.py`

**Step 1: Write failing tests**

```python
# tests/test_clusterer.py
import pytest
from confluence_engine.engine.clusterer import Clusterer
from confluence_engine.models import Level, Zone


def _level(price: float, method: str = "test", label: str = "L1",
           tf: str = "daily", family: str = "pivot") -> Level:
    return Level(
        price=price, method=method, label=label,
        timeframe=tf, direction="resistance",
        temporal_origin="2026-03-07", weight=1.0,
    )


class TestClusterer:
    def setup_method(self):
        self.clusterer = Clusterer(zone_width=5.0)

    def test_levels_within_width_cluster_together(self):
        levels = [
            _level(6850.0, "camarilla", "H3"),
            _level(6852.0, "standard_pivots", "R1"),
            _level(6851.0, "prior_session", "PDH"),
        ]
        zones = self.clusterer.cluster(levels)
        assert len(zones) == 1
        assert zones[0].method_count == 3

    def test_distant_levels_form_separate_zones(self):
        levels = [
            _level(6850.0, "camarilla", "H3"),
            _level(6900.0, "standard_pivots", "R2"),
        ]
        zones = self.clusterer.cluster(levels)
        assert len(zones) == 2

    def test_center_is_weight_adjusted(self):
        levels = [
            Level(price=6850.0, method="camarilla", label="H3",
                  timeframe="daily", direction="resistance",
                  temporal_origin="2026-03-07", weight=2.0),
            Level(price=6854.0, method="standard_pivots", label="R1",
                  timeframe="daily", direction="resistance",
                  temporal_origin="2026-03-07", weight=1.0),
        ]
        zones = self.clusterer.cluster(levels)
        # Weighted avg: (6850*2 + 6854*1) / 3 = 6851.33
        assert abs(zones[0].center_price - 6851.33) < 0.01

    def test_empty_input_returns_empty(self):
        zones = self.clusterer.cluster([])
        assert zones == []

    def test_single_level_forms_zone(self):
        levels = [_level(6850.0)]
        zones = self.clusterer.cluster(levels)
        assert len(zones) == 1
        assert zones[0].method_count == 1

    def test_methods_list_is_unique(self):
        levels = [
            _level(6850.0, "camarilla", "H3"),
            _level(6851.0, "camarilla", "H4"),  # same method, different label
        ]
        zones = self.clusterer.cluster(levels)
        assert zones[0].method_count == 1
        assert zones[0].methods == ["camarilla"]

    def test_timeframes_list_is_unique(self):
        levels = [
            _level(6850.0, "camarilla", "H3", "daily"),
            _level(6851.0, "standard_pivots", "R1", "daily"),
            _level(6852.0, "prior_session", "PWH", "weekly"),
        ]
        zones = self.clusterer.cluster(levels)
        assert set(zones[0].timeframes) == {"daily", "weekly"}

    def test_zones_sorted_by_price(self):
        levels = [
            _level(6900.0, "a"),
            _level(6800.0, "b"),
            _level(6850.0, "c"),
        ]
        zones = self.clusterer.cluster(levels)
        prices = [z.center_price for z in zones]
        assert prices == sorted(prices)
```

**Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_clusterer.py -v
```

**Step 3: Implement Clusterer**

```python
# src/confluence_engine/engine/__init__.py
```

```python
# src/confluence_engine/engine/clusterer.py
from __future__ import annotations

from confluence_engine.models import Level, Zone


class Clusterer:
    """Groups nearby levels into zones using sliding-window density clustering."""

    def __init__(self, zone_width: float = 5.0):
        self.zone_width = zone_width

    def cluster(self, levels: list[Level]) -> list[Zone]:
        if not levels:
            return []

        sorted_levels = sorted(levels, key=lambda l: l.price)
        clusters: list[list[Level]] = []
        current_cluster: list[Level] = [sorted_levels[0]]

        for level in sorted_levels[1:]:
            cluster_center = self._weighted_center(current_cluster)
            if abs(level.price - cluster_center) <= self.zone_width:
                current_cluster.append(level)
            else:
                clusters.append(current_cluster)
                current_cluster = [level]

        clusters.append(current_cluster)

        return [self._make_zone(c) for c in clusters]

    def _weighted_center(self, levels: list[Level]) -> float:
        total_weight = sum(l.weight for l in levels)
        if total_weight == 0:
            return sum(l.price for l in levels) / len(levels)
        return sum(l.price * l.weight for l in levels) / total_weight

    def _make_zone(self, levels: list[Level]) -> Zone:
        methods = sorted(set(l.method for l in levels))
        timeframes = sorted(set(l.timeframe for l in levels))
        return Zone(
            center_price=round(self._weighted_center(levels), 2),
            width=self.zone_width,
            levels=levels,
            method_count=len(methods),
            methods=methods,
            timeframes=timeframes,
        )
```

**Step 4: Run tests**

```bash
uv run pytest tests/test_clusterer.py -v
```

Expected: 8 passed

**Step 5: Commit**

```bash
git add src/confluence_engine/engine/ tests/test_clusterer.py
git commit -m "feat: implement ATR-adaptive zone clustering

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 9: Zone Scorer

**Files:**
- Create: `src/confluence_engine/engine/scorer.py`
- Create: `tests/test_scorer.py`

**Step 1: Write failing tests**

```python
# tests/test_scorer.py
import pytest
from confluence_engine.engine.scorer import Scorer
from confluence_engine.models import Level, Zone, ScoredZone


def _level(price: float, method: str, label: str,
           tf: str = "daily", family: str = "pivot") -> Level:
    return Level(
        price=price, method=method, label=label,
        timeframe=tf, direction="resistance",
        temporal_origin="2026-03-07", weight=1.0,
    )


def _zone(levels: list[Level]) -> Zone:
    methods = sorted(set(l.method for l in levels))
    timeframes = sorted(set(l.timeframe for l in levels))
    center = sum(l.price for l in levels) / len(levels)
    return Zone(
        center_price=round(center, 2),
        width=5.0,
        levels=levels,
        method_count=len(methods),
        methods=methods,
        timeframes=timeframes,
    )


class TestScorer:
    def setup_method(self):
        self.scorer = Scorer(
            method_families={
                "camarilla": "pivot",
                "standard_pivots": "pivot",
                "prior_session": "session",
                "vwap_bands": "volume",
            }
        )

    def test_high_confluence_scores_a_grade(self):
        """4 diverse methods across timeframes -> A-grade."""
        zone = _zone([
            _level(6850.0, "camarilla", "H3", "daily"),
            _level(6851.0, "vwap_bands", "VWAP+1σ", "intraday"),
            _level(6852.0, "standard_pivots", "R1", "weekly"),
            _level(6849.0, "prior_session", "PDH", "daily"),
        ])
        scored = self.scorer.score(zone, current_price=6830.0)
        assert scored.grade == "A"
        assert scored.score >= 8.0

    def test_low_confluence_scores_c_grade(self):
        """Single method -> C-grade."""
        zone = _zone([
            _level(6850.0, "camarilla", "H3", "daily"),
        ])
        scored = self.scorer.score(zone, current_price=6830.0)
        assert scored.grade == "C"
        assert scored.score < 5.0

    def test_same_family_penalizes_diversity(self):
        """Two methods from same family score lower diversity than two from different."""
        same_family_zone = _zone([
            _level(6850.0, "camarilla", "H3"),
            _level(6851.0, "standard_pivots", "R1"),
        ])
        diff_family_zone = _zone([
            _level(6850.0, "camarilla", "H3"),
            _level(6851.0, "vwap_bands", "VWAP"),
        ])
        scored_same = self.scorer.score(same_family_zone, current_price=6830.0)
        scored_diff = self.scorer.score(diff_family_zone, current_price=6830.0)
        assert scored_diff.method_diversity > scored_same.method_diversity

    def test_higher_timeframe_scores_higher(self):
        """Weekly level contributes more than daily-only."""
        daily_zone = _zone([
            _level(6850.0, "camarilla", "H3", "daily"),
            _level(6851.0, "vwap_bands", "VWAP", "daily"),
        ])
        weekly_zone = _zone([
            _level(6850.0, "camarilla", "H3", "weekly"),
            _level(6851.0, "vwap_bands", "VWAP", "daily"),
        ])
        scored_daily = self.scorer.score(daily_zone, current_price=6830.0)
        scored_weekly = self.scorer.score(weekly_zone, current_price=6830.0)
        assert scored_weekly.timeframe_weight > scored_daily.timeframe_weight

    def test_score_zones_batch(self):
        """Batch scoring returns sorted list."""
        zones = [
            _zone([_level(6850.0, "camarilla", "H3")]),
            _zone([
                _level(6900.0, "camarilla", "H4"),
                _level(6901.0, "vwap_bands", "VWAP+2σ"),
                _level(6899.0, "prior_session", "PWH", "weekly"),
            ]),
        ]
        scored = self.scorer.score_zones(zones, current_price=6830.0)
        assert len(scored) == 2
        assert scored[0].score >= scored[1].score  # sorted desc
```

**Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_scorer.py -v
```

**Step 3: Implement Scorer**

```python
# src/confluence_engine/engine/scorer.py
from __future__ import annotations

from confluence_engine.models import Zone, ScoredZone


TIMEFRAME_WEIGHTS = {
    "monthly": 3.0,
    "weekly": 2.0,
    "daily": 1.0,
    "intraday": 0.5,
}


class Scorer:
    """Scores zones by confluence: method count, diversity, timeframe, freshness."""

    def __init__(self, method_families: dict[str, str] | None = None):
        self.method_families = method_families or {}

    def score(self, zone: Zone, current_price: float) -> ScoredZone:
        method_count_score = zone.method_count * 1.0
        diversity = self._method_diversity(zone)
        diversity_score = diversity * 1.5
        tf_weight = self._timeframe_weight(zone)
        tf_score = tf_weight * 2.0
        freshness = self._freshness(zone, current_price)
        freshness_score = freshness * 0.5

        total = method_count_score + diversity_score + tf_score + freshness_score

        if total >= 8.0:
            grade = "A"
        elif total >= 5.0:
            grade = "B"
        else:
            grade = "C"

        return ScoredZone(
            zone=zone,
            score=round(total, 2),
            grade=grade,
            method_diversity=round(diversity, 3),
            timeframe_weight=round(tf_weight, 3),
            freshness=round(freshness, 3),
        )

    def score_zones(self, zones: list[Zone], current_price: float) -> list[ScoredZone]:
        scored = [self.score(zone, current_price) for zone in zones]
        scored.sort(key=lambda s: s.score, reverse=True)
        return scored

    def _method_diversity(self, zone: Zone) -> float:
        if zone.method_count <= 1:
            return 0.0
        families = set()
        for method_name in zone.methods:
            family = self.method_families.get(method_name, method_name)
            families.add(family)
        return len(families) / zone.method_count

    def _timeframe_weight(self, zone: Zone) -> float:
        if not zone.timeframes:
            return 0.0
        return max(TIMEFRAME_WEIGHTS.get(tf, 0.5) for tf in zone.timeframes)

    def _freshness(self, zone: Zone, current_price: float) -> float:
        if current_price == 0:
            return 0.5
        distance_pct = abs(zone.center_price - current_price) / current_price
        # Zones further from current price get a slight freshness boost
        # (they haven't been tested recently)
        return min(distance_pct * 100, 1.0)
```

**Step 4: Run tests**

```bash
uv run pytest tests/test_scorer.py -v
```

Expected: 5 passed

**Step 5: Commit**

```bash
git add src/confluence_engine/engine/scorer.py tests/test_scorer.py
git commit -m "feat: implement zone scoring with diversity and timeframe weighting

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 10: Data Fetcher + DuckDB Cache

**Files:**
- Create: `src/confluence_engine/data/__init__.py`
- Create: `src/confluence_engine/data/fetcher.py`
- Create: `src/confluence_engine/data/cache.py`
- Create: `tests/test_data.py`

**Step 1: Write failing tests**

```python
# tests/test_data.py
import pytest
import pandas as pd
from pathlib import Path
from confluence_engine.data.cache import DuckDBCache


class TestDuckDBCache:
    def test_write_and_read(self, tmp_path):
        db_path = str(tmp_path / "test.duckdb")
        cache = DuckDBCache(db_path)

        df = pd.DataFrame({
            "open": [6800.0], "high": [6850.0], "low": [6790.0],
            "close": [6820.0], "volume": [100000],
        }, index=pd.DatetimeIndex([pd.Timestamp("2026-03-07")]))

        cache.write("ES=F", "daily", df)
        result = cache.read("ES=F", "daily")

        assert result is not None
        assert len(result) == 1
        assert result.iloc[0]["close"] == 6820.0

    def test_read_nonexistent_returns_none(self, tmp_path):
        db_path = str(tmp_path / "test.duckdb")
        cache = DuckDBCache(db_path)
        result = cache.read("ES=F", "daily")
        assert result is None

    def test_upsert_does_not_duplicate(self, tmp_path):
        db_path = str(tmp_path / "test.duckdb")
        cache = DuckDBCache(db_path)

        df = pd.DataFrame({
            "open": [6800.0], "high": [6850.0], "low": [6790.0],
            "close": [6820.0], "volume": [100000],
        }, index=pd.DatetimeIndex([pd.Timestamp("2026-03-07")]))

        cache.write("ES=F", "daily", df)
        cache.write("ES=F", "daily", df)  # Write again
        result = cache.read("ES=F", "daily")
        assert len(result) == 1

    def test_is_fresh_today(self, tmp_path):
        db_path = str(tmp_path / "test.duckdb")
        cache = DuckDBCache(db_path)

        df = pd.DataFrame({
            "open": [6800.0], "high": [6850.0], "low": [6790.0],
            "close": [6820.0], "volume": [100000],
        }, index=pd.DatetimeIndex([pd.Timestamp.now().normalize()]))

        cache.write("ES=F", "daily", df)
        assert cache.is_fresh("ES=F", "daily") is True

    def test_is_fresh_stale(self, tmp_path):
        db_path = str(tmp_path / "test.duckdb")
        cache = DuckDBCache(db_path)
        assert cache.is_fresh("ES=F", "daily") is False
```

**Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_data.py -v
```

**Step 3: Implement DuckDB cache**

```python
# src/confluence_engine/data/__init__.py
```

```python
# src/confluence_engine/data/cache.py
from __future__ import annotations

from datetime import date

import duckdb
import pandas as pd


class DuckDBCache:
    """Write-through DuckDB cache for OHLCV data."""

    def __init__(self, db_path: str = "data/confluence.duckdb"):
        self.db_path = db_path
        self._conn = duckdb.connect(db_path)
        self._init_tables()

    def _init_tables(self):
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS ohlcv (
                symbol    VARCHAR,
                timeframe VARCHAR,
                ts        TIMESTAMP,
                open      DOUBLE,
                high      DOUBLE,
                low       DOUBLE,
                close     DOUBLE,
                volume    BIGINT,
                PRIMARY KEY (symbol, timeframe, ts)
            )
        """)

    def write(self, symbol: str, timeframe: str, df: pd.DataFrame) -> None:
        if df.empty:
            return
        records = df.copy()
        records["symbol"] = symbol
        records["timeframe"] = timeframe
        records["ts"] = records.index

        self._conn.execute(
            "DELETE FROM ohlcv WHERE symbol = ? AND timeframe = ? AND ts IN "
            "(SELECT ts FROM records)",
            [symbol, timeframe],
        )
        self._conn.execute(
            "INSERT INTO ohlcv SELECT symbol, timeframe, ts, open, high, low, close, volume "
            "FROM records"
        )

    def read(self, symbol: str, timeframe: str,
             limit: int | None = None) -> pd.DataFrame | None:
        query = "SELECT ts, open, high, low, close, volume FROM ohlcv "
        query += "WHERE symbol = ? AND timeframe = ? ORDER BY ts"
        if limit:
            query += f" LIMIT {limit}"

        result = self._conn.execute(query, [symbol, timeframe]).fetchdf()
        if result.empty:
            return None

        result = result.set_index("ts")
        result.index = pd.DatetimeIndex(result.index)
        return result

    def is_fresh(self, symbol: str, timeframe: str) -> bool:
        result = self._conn.execute(
            "SELECT MAX(ts) as latest FROM ohlcv WHERE symbol = ? AND timeframe = ?",
            [symbol, timeframe],
        ).fetchone()
        if result is None or result[0] is None:
            return False
        latest = pd.Timestamp(result[0]).date()
        return latest >= date.today()

    def close(self):
        self._conn.close()
```

**Step 4: Implement fetcher**

```python
# src/confluence_engine/data/fetcher.py
from __future__ import annotations

import os
from datetime import datetime, timedelta

import pandas as pd
import yfinance as yf

from confluence_engine.data.cache import DuckDBCache


class DataFetcher:
    """Fetches OHLCV data from yfinance (higher TFs) and Alpaca (intraday).
    Write-through caches to DuckDB."""

    def __init__(self, cache: DuckDBCache):
        self.cache = cache

    def fetch(self, symbol: str, timeframes: list[str],
              force: bool = False) -> dict[str, pd.DataFrame]:
        result = {}
        for tf in timeframes:
            if not force and self.cache.is_fresh(symbol, tf):
                cached = self.cache.read(symbol, tf)
                if cached is not None:
                    result[tf] = cached
                    continue

            if tf == "intraday":
                df = self._fetch_intraday(symbol)
            else:
                df = self._fetch_yfinance(symbol, tf)

            if df is not None and not df.empty:
                self.cache.write(symbol, tf, df)
                result[tf] = df

        return result

    def _fetch_yfinance(self, symbol: str, timeframe: str) -> pd.DataFrame | None:
        interval_map = {"daily": "1d", "weekly": "1wk", "monthly": "1mo"}
        interval = interval_map.get(timeframe)
        if interval is None:
            return None

        period = "6mo" if timeframe == "daily" else "2y"
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period, interval=interval)

        if df.empty:
            return None

        df.columns = [c.lower() for c in df.columns]
        return df[["open", "high", "low", "close", "volume"]]

    def _fetch_intraday(self, symbol: str) -> pd.DataFrame | None:
        """Fetch intraday bars from Alpaca. Falls back to yfinance 1h if no Alpaca keys."""
        api_key = os.getenv("ALPACA_API_KEY")
        secret_key = os.getenv("ALPACA_SECRET_KEY")

        if api_key and secret_key:
            return self._fetch_alpaca_intraday(symbol, api_key, secret_key)

        # Fallback: yfinance 1h bars (less granular but functional)
        ticker = yf.Ticker(symbol)
        df = ticker.history(period="5d", interval="1h")
        if df.empty:
            return None
        df.columns = [c.lower() for c in df.columns]
        return df[["open", "high", "low", "close", "volume"]]

    def _fetch_alpaca_intraday(self, symbol: str, api_key: str,
                                secret_key: str) -> pd.DataFrame | None:
        from alpaca.data.historical import StockHistoricalDataClient
        from alpaca.data.requests import StockBarsRequest
        from alpaca.data.timeframe import TimeFrame

        client = StockHistoricalDataClient(api_key, secret_key)

        # Map futures symbols for Alpaca
        alpaca_symbol = symbol.replace("=F", "")

        request = StockBarsRequest(
            symbol_or_symbols=alpaca_symbol,
            timeframe=TimeFrame.Minute,
            start=datetime.now() - timedelta(days=1),
        )

        bars = client.get_stock_bars(request)
        df = bars.df

        if df.empty:
            return None

        if isinstance(df.index, pd.MultiIndex):
            df = df.droplevel(0)

        df.columns = [c.lower() for c in df.columns]
        return df[["open", "high", "low", "close", "volume"]]
```

**Step 5: Run tests**

```bash
uv run pytest tests/test_data.py -v
```

Expected: 5 passed

**Step 6: Commit**

```bash
git add src/confluence_engine/data/ tests/test_data.py
git commit -m "feat: add DuckDB cache and yfinance/Alpaca data fetcher

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 11: Pipeline Orchestrator

**Files:**
- Create: `src/confluence_engine/engine/pipeline.py`
- Create: `tests/test_pipeline.py`

**Step 1: Write failing tests**

```python
# tests/test_pipeline.py
import pytest
from unittest.mock import MagicMock, patch
from confluence_engine.engine.pipeline import Pipeline
from confluence_engine.models import ScoredZone


class TestPipeline:
    def test_compute_zones_returns_scored_zones(self, ohlcv_dict):
        """Integration: pipeline produces scored zones from OHLCV data."""
        mock_fetcher = MagicMock()
        mock_fetcher.fetch.return_value = ohlcv_dict

        pipeline = Pipeline(
            config_dir="config",
            fetcher=mock_fetcher,
        )
        zones = pipeline.compute_zones("ES=F")

        assert isinstance(zones, list)
        assert len(zones) > 0
        assert all(isinstance(z, ScoredZone) for z in zones)

    def test_zones_sorted_by_score_descending(self, ohlcv_dict):
        mock_fetcher = MagicMock()
        mock_fetcher.fetch.return_value = ohlcv_dict

        pipeline = Pipeline(config_dir="config", fetcher=mock_fetcher)
        zones = pipeline.compute_zones("ES=F")

        scores = [z.score for z in zones]
        assert scores == sorted(scores, reverse=True)

    def test_zones_have_valid_grades(self, ohlcv_dict):
        mock_fetcher = MagicMock()
        mock_fetcher.fetch.return_value = ohlcv_dict

        pipeline = Pipeline(config_dir="config", fetcher=mock_fetcher)
        zones = pipeline.compute_zones("ES=F")

        for zone in zones:
            assert zone.grade in ("A", "B", "C")

    def test_recompute_forces_fresh_fetch(self, ohlcv_dict):
        mock_fetcher = MagicMock()
        mock_fetcher.fetch.return_value = ohlcv_dict

        pipeline = Pipeline(config_dir="config", fetcher=mock_fetcher)
        pipeline.recompute("ES=F")

        mock_fetcher.fetch.assert_called_once_with("ES=F", pytest.ANY, force=True)
```

**Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_pipeline.py -v
```

**Step 3: Implement Pipeline**

```python
# src/confluence_engine/engine/pipeline.py
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pandas_ta as ta
import yaml

from confluence_engine.data.fetcher import DataFetcher
from confluence_engine.engine.clusterer import Clusterer
from confluence_engine.engine.scorer import Scorer
from confluence_engine.methods.registry import MethodRegistry
from confluence_engine.models import Level, ScoredZone


class Pipeline:
    """Orchestrates: fetch -> compute levels -> cluster -> score."""

    def __init__(self, config_dir: str = "config", fetcher: DataFetcher | None = None):
        self.config_dir = Path(config_dir)
        self.fetcher = fetcher

        # Load configs
        methods_path = self.config_dir / "methods.yaml"
        self.registry = MethodRegistry(config_path=str(methods_path))

        weights_path = self.config_dir / "weights.json"
        with open(weights_path) as f:
            self.weights = json.load(f)

        # Build method families map for scorer
        with open(methods_path) as f:
            methods_config = yaml.safe_load(f) or {}
        self.method_families = {
            name: cfg.get("family", name)
            for name, cfg in methods_config.items()
        }

        self.scorer = Scorer(method_families=self.method_families)

    def compute_zones(self, symbol: str) -> list[ScoredZone]:
        # Collect all timeframes needed
        all_timeframes = set()
        for method in self.registry.get_enabled_methods():
            config = self._get_method_config(method.name)
            for tf in config.get("timeframes", ["daily"]):
                all_timeframes.add(tf)

        # Fetch data
        ohlcv = self.fetcher.fetch(symbol, list(all_timeframes))

        # Compute ATR for adaptive zone width
        zone_width = self._compute_zone_width(ohlcv)

        # Compute levels from all methods
        all_levels: list[Level] = []
        for method in self.registry.get_enabled_methods():
            levels = method.compute_levels(ohlcv)
            all_levels.extend(levels)

        # Cluster and score
        clusterer = Clusterer(zone_width=zone_width)
        zones = clusterer.cluster(all_levels)

        current_price = self._get_current_price(ohlcv)
        scored = self.scorer.score_zones(zones, current_price)

        return scored

    def recompute(self, symbol: str) -> list[ScoredZone]:
        all_timeframes = set()
        for method in self.registry.get_enabled_methods():
            config = self._get_method_config(method.name)
            for tf in config.get("timeframes", ["daily"]):
                all_timeframes.add(tf)

        # Force fresh fetch
        self.fetcher.fetch(symbol, list(all_timeframes), force=True)
        return self.compute_zones(symbol)

    def _compute_zone_width(self, ohlcv: dict[str, pd.DataFrame]) -> float:
        df = ohlcv.get("daily")
        if df is None or len(df) < 14:
            return 5.0  # Default fallback

        atr = ta.atr(df["high"], df["low"], df["close"], length=14)
        if atr is None or atr.empty:
            return 5.0

        current_atr = float(atr.iloc[-1])
        return current_atr * 0.15

    def _get_current_price(self, ohlcv: dict[str, pd.DataFrame]) -> float:
        for tf in ["intraday", "daily"]:
            df = ohlcv.get(tf)
            if df is not None and not df.empty:
                return float(df.iloc[-1]["close"])
        return 0.0

    def _get_method_config(self, method_name: str) -> dict:
        methods_path = self.config_dir / "methods.yaml"
        with open(methods_path) as f:
            config = yaml.safe_load(f) or {}
        return config.get(method_name, {})
```

**Step 4: Run tests**

```bash
uv run pytest tests/test_pipeline.py -v
```

Expected: 4 passed

**Step 5: Commit**

```bash
git add src/confluence_engine/engine/pipeline.py tests/test_pipeline.py
git commit -m "feat: implement pipeline orchestrator (fetch -> compute -> cluster -> score)

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 12: FastAPI REST API

**Files:**
- Create: `src/confluence_engine/api/__init__.py`
- Create: `src/confluence_engine/api/app.py`
- Create: `src/confluence_engine/api/routes.py`
- Create: `tests/test_api.py`

**Step 1: Write failing tests**

```python
# tests/test_api.py
import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from confluence_engine.api.app import create_app
from confluence_engine.models import Level, Zone, ScoredZone


@pytest.fixture
def mock_scored_zones():
    level = Level(
        price=6850.0, method="camarilla", label="H3",
        timeframe="daily", direction="resistance",
        temporal_origin="2026-03-07", weight=1.2,
    )
    zone = Zone(
        center_price=6850.0, width=3.5, levels=[level],
        method_count=1, methods=["camarilla"], timeframes=["daily"],
    )
    return [ScoredZone(
        zone=zone, score=5.5, grade="B",
        method_diversity=0.0, timeframe_weight=1.0, freshness=0.3,
    )]


@pytest.fixture
def client(mock_scored_zones):
    mock_pipeline = MagicMock()
    mock_pipeline.compute_zones.return_value = mock_scored_zones
    mock_pipeline.recompute.return_value = mock_scored_zones

    app = create_app(pipeline=mock_pipeline)
    return TestClient(app)


class TestZonesEndpoint:
    def test_get_zones(self, client):
        resp = client.get("/api/zones/ES=F")
        assert resp.status_code == 200
        data = resp.json()
        assert "zones" in data
        assert "meta" in data
        assert len(data["zones"]) == 1

    def test_zone_response_shape(self, client):
        resp = client.get("/api/zones/ES=F")
        zone = resp.json()["zones"][0]
        assert "center_price" in zone
        assert "score" in zone
        assert "grade" in zone
        assert "methods" in zone
        assert "levels" in zone


class TestMethodsEndpoint:
    def test_get_methods(self, client):
        resp = client.get("/api/methods")
        assert resp.status_code == 200


class TestRecomputeEndpoint:
    def test_recompute(self, client):
        resp = client.post("/api/recompute/ES=F")
        assert resp.status_code == 200
        data = resp.json()
        assert "zones" in data
```

**Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_api.py -v
```

**Step 3: Implement API**

```python
# src/confluence_engine/api/__init__.py
```

```python
# src/confluence_engine/api/app.py
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from confluence_engine.api.routes import create_router
from confluence_engine.engine.pipeline import Pipeline


def create_app(pipeline: Pipeline | None = None) -> FastAPI:
    app = FastAPI(
        title="Confluence Engine",
        description="Multi-method price level aggregation API",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if pipeline is None:
        from confluence_engine.data.cache import DuckDBCache
        from confluence_engine.data.fetcher import DataFetcher
        import os

        db_path = os.getenv("DUCKDB_PATH", "data/confluence.duckdb")
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        cache = DuckDBCache(db_path)
        fetcher = DataFetcher(cache)
        pipeline = Pipeline(config_dir="config", fetcher=fetcher)

    app.state.pipeline = pipeline

    router = create_router()
    app.include_router(router, prefix="/api")

    return app
```

```python
# src/confluence_engine/api/routes.py
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Request

from confluence_engine.models import ScoredZone


def create_router() -> APIRouter:
    router = APIRouter()

    @router.get("/zones/{symbol}")
    def get_zones(symbol: str, request: Request):
        pipeline = request.app.state.pipeline
        zones = pipeline.compute_zones(symbol)
        return _format_response(symbol, zones)

    @router.post("/recompute/{symbol}")
    def recompute(symbol: str, request: Request):
        pipeline = request.app.state.pipeline
        zones = pipeline.recompute(symbol)
        return _format_response(symbol, zones)

    @router.get("/methods")
    def get_methods(request: Request):
        pipeline = request.app.state.pipeline
        methods = []
        for m in pipeline.registry.get_enabled_methods():
            methods.append({
                "name": m.name,
                "family": m.family,
                "weight": m.weight,
            })
        return {"methods": methods}

    return router


def _format_response(symbol: str, zones: list[ScoredZone]) -> dict:
    return {
        "zones": [
            {
                "center_price": z.zone.center_price,
                "width": z.zone.width,
                "score": z.score,
                "grade": z.grade,
                "method_count": z.zone.method_count,
                "methods": z.zone.methods,
                "timeframes": z.zone.timeframes,
                "method_diversity": z.method_diversity,
                "levels": [
                    {
                        "price": l.price,
                        "method": l.method,
                        "label": l.label,
                        "timeframe": l.timeframe,
                        "direction": l.direction,
                    }
                    for l in z.zone.levels
                ],
            }
            for z in zones
        ],
        "meta": {
            "symbol": symbol,
            "computed_at": datetime.now(timezone.utc).isoformat(),
            "methods_active": len(set(
                l.method for z in zones for l in z.zone.levels
            )),
            "zone_count": len(zones),
        },
    }
```

**Step 4: Run tests**

```bash
uv run pytest tests/test_api.py -v
```

Expected: 4 passed

**Step 5: Commit**

```bash
git add src/confluence_engine/api/ tests/test_api.py
git commit -m "feat: add FastAPI REST API (zones, methods, recompute)

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 13: CLI Scanner Script

**Files:**
- Create: `scripts/daily_scan.py`

**Step 1: Implement CLI scanner**

```python
# scripts/daily_scan.py
"""CLI: compute and display today's zones for configured symbols."""
from __future__ import annotations

import sys
from pathlib import Path

# Add src to path for direct script execution
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from dotenv import load_dotenv

load_dotenv()

from confluence_engine.data.cache import DuckDBCache
from confluence_engine.data.fetcher import DataFetcher
from confluence_engine.engine.pipeline import Pipeline


def main():
    import os
    import yaml

    db_path = os.getenv("DUCKDB_PATH", "data/confluence.duckdb")
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    cache = DuckDBCache(db_path)
    fetcher = DataFetcher(cache)
    pipeline = Pipeline(config_dir="config", fetcher=fetcher)

    # Load symbols
    with open("config/symbols.yaml") as f:
        config = yaml.safe_load(f)

    symbols = [s["symbol"] for s in config.get("symbols", [])]

    for symbol in symbols:
        print(f"\n{'='*60}")
        print(f"  {symbol} — Confluence Zones")
        print(f"{'='*60}\n")

        zones = pipeline.compute_zones(symbol)

        if not zones:
            print("  No zones computed.\n")
            continue

        for z in zones:
            grade_color = {"A": "\033[32m", "B": "\033[33m", "C": "\033[90m"}
            reset = "\033[0m"
            color = grade_color.get(z.grade, "")

            print(f"  {color}[{z.grade}] {z.zone.center_price:>10.2f}  "
                  f"score={z.score:.1f}  methods={z.zone.method_count}  "
                  f"{', '.join(z.zone.methods)}{reset}")

            for level in z.zone.levels:
                print(f"       {level.price:>10.2f}  {level.method:<18} "
                      f"{level.label:<8} {level.timeframe}")
            print()

    cache.close()


if __name__ == "__main__":
    main()
```

**Step 2: Test manually**

```bash
uv run python scripts/daily_scan.py
```

Expected: Zones printed for ES=F and NQ=F (or error about data if markets are closed — that's fine for now).

**Step 3: Commit**

```bash
git add scripts/daily_scan.py
git commit -m "feat: add CLI daily scanner script

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 14: React Frontend — Scaffold + API Integration

**Files:**
- Create: `frontend/` (Vite scaffold)
- Create: `frontend/src/services/api.ts`
- Create: `frontend/src/types.ts`

**Step 1: Scaffold React app**

```bash
cd /home/jryan/projects/personal/confluence-engine
npm create vite@latest frontend -- --template react-ts
cd frontend
npm install
npm install lightweight-charts zustand lucide-react
npm install -D tailwindcss @tailwindcss/vite
```

**Step 2: Configure Tailwind**

Update `frontend/vite.config.ts`:
```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
```

Update `frontend/src/index.css`:
```css
@import "tailwindcss";

:root {
  --bg-primary: #0a0c0f;
  --bg-secondary: #12151a;
  --bg-tertiary: #1a1d24;
  --text-primary: #f8fafc;
  --text-secondary: #94a3b8;
  --text-dim: #64748b;
  --accent: #3b82f6;
  --grade-a: #22c55e;
  --grade-b: #eab308;
  --grade-c: #64748b;
  --border: #1e293b;
}

[data-theme="light"] {
  --bg-primary: #f8fafc;
  --bg-secondary: #f1f5f9;
  --bg-tertiary: #e2e8f0;
  --text-primary: #0f172a;
  --text-secondary: #334155;
  --text-dim: #64748b;
  --accent: #2563eb;
  --grade-a: #16a34a;
  --grade-b: #ca8a04;
  --grade-c: #94a3b8;
  --border: #cbd5e1;
}

body {
  background-color: var(--bg-primary);
  color: var(--text-primary);
  font-family: 'Inter', system-ui, -apple-system, sans-serif;
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
  }
}
```

**Step 3: Create types and API service**

```typescript
// frontend/src/types.ts
export interface Level {
  price: number
  method: string
  label: string
  timeframe: string
  direction: string
}

export interface ScoredZone {
  center_price: number
  width: number
  score: number
  grade: 'A' | 'B' | 'C'
  method_count: number
  methods: string[]
  timeframes: string[]
  method_diversity: number
  levels: Level[]
}

export interface ZonesResponse {
  zones: ScoredZone[]
  meta: {
    symbol: string
    computed_at: string
    methods_active: number
    zone_count: number
  }
}

export interface MethodInfo {
  name: string
  family: string
  weight: number
}
```

```typescript
// frontend/src/services/api.ts
import type { ZonesResponse, MethodInfo } from '../types'

const BASE = '/api'

export async function fetchZones(symbol: string): Promise<ZonesResponse> {
  const res = await fetch(`${BASE}/zones/${encodeURIComponent(symbol)}`)
  if (!res.ok) throw new Error(`Failed to fetch zones: ${res.statusText}`)
  return res.json()
}

export async function recompute(symbol: string): Promise<ZonesResponse> {
  const res = await fetch(`${BASE}/recompute/${encodeURIComponent(symbol)}`, {
    method: 'POST',
  })
  if (!res.ok) throw new Error(`Failed to recompute: ${res.statusText}`)
  return res.json()
}

export async function fetchMethods(): Promise<{ methods: MethodInfo[] }> {
  const res = await fetch(`${BASE}/methods`)
  if (!res.ok) throw new Error(`Failed to fetch methods: ${res.statusText}`)
  return res.json()
}
```

**Step 4: Commit**

```bash
cd /home/jryan/projects/personal/confluence-engine
git add frontend/
git commit -m "feat: scaffold React frontend with Vite, Tailwind, API service

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 15: React Frontend — Dashboard Components

**Files:**
- Create: `frontend/src/store.ts`
- Create: `frontend/src/components/ZoneChart.tsx`
- Create: `frontend/src/components/ZoneTable.tsx`
- Create: `frontend/src/components/MethodWeights.tsx`
- Create: `frontend/src/components/Header.tsx`
- Modify: `frontend/src/App.tsx`

**Step 1: Create Zustand store**

```typescript
// frontend/src/store.ts
import { create } from 'zustand'
import type { ScoredZone, MethodInfo } from './types'
import { fetchZones, fetchMethods, recompute as apiRecompute } from './services/api'

interface EngineStore {
  symbol: string
  zones: ScoredZone[]
  methods: MethodInfo[]
  computedAt: string | null
  loading: boolean
  error: string | null

  setSymbol: (symbol: string) => void
  loadZones: () => Promise<void>
  loadMethods: () => Promise<void>
  recompute: () => Promise<void>
}

export const useEngineStore = create<EngineStore>((set, get) => ({
  symbol: 'ES=F',
  zones: [],
  methods: [],
  computedAt: null,
  loading: false,
  error: null,

  setSymbol: (symbol) => {
    set({ symbol })
    get().loadZones()
  },

  loadZones: async () => {
    set({ loading: true, error: null })
    try {
      const data = await fetchZones(get().symbol)
      set({ zones: data.zones, computedAt: data.meta.computed_at, loading: false })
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

  recompute: async () => {
    set({ loading: true, error: null })
    try {
      const data = await apiRecompute(get().symbol)
      set({ zones: data.zones, computedAt: data.meta.computed_at, loading: false })
    } catch (e) {
      set({ error: (e as Error).message, loading: false })
    }
  },
}))
```

**Step 2: Create Header component**

```tsx
// frontend/src/components/Header.tsx
import { useEngineStore } from '../store'
import { RefreshCw } from 'lucide-react'

const SYMBOLS = ['ES=F', 'NQ=F']

export function Header() {
  const { symbol, setSymbol, recompute, loading } = useEngineStore()

  return (
    <header style={{
      display: 'flex', alignItems: 'center', justifyContent: 'space-between',
      padding: '12px 24px', borderBottom: '1px solid var(--border)',
      backgroundColor: 'var(--bg-secondary)',
    }}>
      <h1 style={{ fontSize: '1.25rem', fontWeight: 700, color: 'var(--text-primary)' }}>
        CONFLUENCE ENGINE
      </h1>
      <div style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
        {SYMBOLS.map((s) => (
          <button
            key={s}
            onClick={() => setSymbol(s)}
            style={{
              padding: '6px 16px', borderRadius: '6px', border: 'none',
              cursor: 'pointer', fontWeight: 600, fontSize: '0.875rem',
              backgroundColor: symbol === s ? 'var(--accent)' : 'var(--bg-tertiary)',
              color: symbol === s ? '#fff' : 'var(--text-secondary)',
              transition: 'background-color 0.2s',
            }}
          >
            {s}
          </button>
        ))}
        <button
          onClick={recompute}
          disabled={loading}
          style={{
            display: 'flex', alignItems: 'center', gap: '6px',
            padding: '6px 16px', borderRadius: '6px', border: 'none',
            cursor: loading ? 'wait' : 'pointer',
            backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-secondary)',
            fontSize: '0.875rem',
          }}
        >
          <RefreshCw size={14} style={{
            animation: loading ? 'spin 1s linear infinite' : 'none',
          }} />
          Recompute
        </button>
      </div>
    </header>
  )
}
```

**Step 3: Create ZoneTable component**

```tsx
// frontend/src/components/ZoneTable.tsx
import { useState } from 'react'
import { useEngineStore } from '../store'
import type { ScoredZone } from '../types'

const GRADE_COLORS = { A: 'var(--grade-a)', B: 'var(--grade-b)', C: 'var(--grade-c)' }

export function ZoneTable() {
  const { zones, loading } = useEngineStore()
  const [expanded, setExpanded] = useState<number | null>(null)

  if (loading) return <div style={{ padding: '24px', color: 'var(--text-dim)' }}>Loading...</div>
  if (zones.length === 0) return <div style={{ padding: '24px', color: 'var(--text-dim)' }}>No zones computed</div>

  return (
    <div style={{ padding: '16px' }}>
      <h2 style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '12px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
        Scored Zones
      </h2>
      {zones.map((z, i) => (
        <ZoneRow key={i} zone={z} expanded={expanded === i} onClick={() => setExpanded(expanded === i ? null : i)} />
      ))}
    </div>
  )
}

function ZoneRow({ zone, expanded, onClick }: { zone: ScoredZone; expanded: boolean; onClick: () => void }) {
  return (
    <div
      onClick={onClick}
      style={{
        padding: '10px 12px', marginBottom: '4px', borderRadius: '6px',
        cursor: 'pointer', backgroundColor: expanded ? 'var(--bg-tertiary)' : 'transparent',
        transition: 'background-color 0.15s',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
        <span style={{
          fontWeight: 700, fontSize: '0.875rem', width: '24px',
          color: GRADE_COLORS[zone.grade],
        }}>
          {zone.grade}
        </span>
        <span style={{ fontWeight: 600, fontFamily: 'monospace', fontSize: '1rem', color: 'var(--text-primary)' }}>
          {zone.center_price.toFixed(2)}
        </span>
        <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
          ({zone.method_count} methods)
        </span>
        <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)', marginLeft: 'auto' }}>
          score {zone.score.toFixed(1)}
        </span>
      </div>
      {expanded && (
        <div style={{ marginTop: '8px', paddingLeft: '36px' }}>
          {zone.levels.map((l, j) => (
            <div key={j} style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', padding: '2px 0', fontFamily: 'monospace' }}>
              {l.price.toFixed(2)}  {l.method.padEnd(18)}  {l.label.padEnd(8)}  {l.timeframe}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
```

**Step 4: Create MethodWeights component**

```tsx
// frontend/src/components/MethodWeights.tsx
import { useEngineStore } from '../store'

export function MethodWeights() {
  const { methods } = useEngineStore()

  if (methods.length === 0) return null

  return (
    <div style={{ padding: '16px' }}>
      <h2 style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '12px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
        Method Weights
      </h2>
      {methods.map((m) => (
        <div key={m.name} style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '4px 0' }}>
          <span style={{ width: '8px', height: '8px', borderRadius: '50%', backgroundColor: 'var(--accent)' }} />
          <span style={{ fontSize: '0.8125rem', color: 'var(--text-primary)', flex: 1 }}>
            {m.name.replace(/_/g, ' ')}
          </span>
          <span style={{ fontSize: '0.8125rem', fontFamily: 'monospace', color: 'var(--text-secondary)' }}>
            {m.weight.toFixed(1)}
          </span>
        </div>
      ))}
    </div>
  )
}
```

**Step 5: Create ZoneChart component**

```tsx
// frontend/src/components/ZoneChart.tsx
import { useEffect, useRef } from 'react'
import { createChart, type IChartApi } from 'lightweight-charts'
import { useEngineStore } from '../store'

export function ZoneChart() {
  const chartContainerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<IChartApi | null>(null)
  const { zones } = useEngineStore()

  useEffect(() => {
    if (!chartContainerRef.current) return

    const chart = createChart(chartContainerRef.current, {
      layout: {
        background: { color: 'var(--bg-primary)' },
        textColor: 'var(--text-secondary)',
      },
      grid: {
        vertLines: { color: 'var(--border)' },
        horzLines: { color: 'var(--border)' },
      },
      width: chartContainerRef.current.clientWidth,
      height: 500,
      crosshair: { mode: 0 },
    })

    chartRef.current = chart

    // Placeholder: add price lines for zones
    const series = chart.addBaselineSeries()

    // Zone price lines
    const gradeColors = { A: '#22c55e', B: '#eab308', C: '#64748b' }
    zones.forEach((z) => {
      if (z.grade === 'C') return // Hide C-grade
      series.createPriceLine({
        price: z.center_price,
        color: gradeColors[z.grade],
        lineWidth: z.grade === 'A' ? 2 : 1,
        lineStyle: z.grade === 'A' ? 0 : 2, // 0=solid, 2=dashed
        axisLabelVisible: true,
        title: `${z.grade} (${z.method_count})`,
      })
    })

    const handleResize = () => {
      if (chartContainerRef.current) {
        chart.applyOptions({ width: chartContainerRef.current.clientWidth })
      }
    }
    window.addEventListener('resize', handleResize)

    return () => {
      window.removeEventListener('resize', handleResize)
      chart.remove()
    }
  }, [zones])

  return (
    <div style={{ padding: '16px' }}>
      <h2 style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '12px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
        Price Chart
      </h2>
      <div ref={chartContainerRef} style={{ borderRadius: '8px', overflow: 'hidden' }} />
      {zones.length === 0 && (
        <div style={{ textAlign: 'center', padding: '48px', color: 'var(--text-dim)' }}>
          Select a symbol and compute zones
        </div>
      )}
    </div>
  )
}
```

**Step 6: Wire up App.tsx**

```tsx
// frontend/src/App.tsx
import { useEffect } from 'react'
import { Header } from './components/Header'
import { ZoneChart } from './components/ZoneChart'
import { ZoneTable } from './components/ZoneTable'
import { MethodWeights } from './components/MethodWeights'
import { useEngineStore } from './store'

function initTheme() {
  const saved = localStorage.getItem('confluence-theme')
  const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches
  const theme = saved || (prefersDark ? 'dark' : 'light')
  document.documentElement.setAttribute('data-theme', theme)
}
initTheme()

export default function App() {
  const { loadZones, loadMethods, error } = useEngineStore()

  useEffect(() => {
    loadZones()
    loadMethods()
  }, [])

  return (
    <div style={{ minHeight: '100vh', backgroundColor: 'var(--bg-primary)' }}>
      <Header />
      {error && (
        <div style={{ padding: '12px 24px', backgroundColor: '#7f1d1d', color: '#fca5a5', fontSize: '0.875rem' }}>
          {error}
        </div>
      )}
      <div style={{
        display: 'grid',
        gridTemplateColumns: '1fr 320px',
        gap: '0',
        height: 'calc(100vh - 57px)',
      }}>
        <div style={{ borderRight: '1px solid var(--border)', overflow: 'auto' }}>
          <ZoneChart />
        </div>
        <div style={{ overflow: 'auto' }}>
          <ZoneTable />
          <div style={{ borderTop: '1px solid var(--border)' }}>
            <MethodWeights />
          </div>
        </div>
      </div>
    </div>
  )
}
```

**Step 7: Test manually**

```bash
# Terminal 1: Start API
cd /home/jryan/projects/personal/confluence-engine
uv run uvicorn confluence_engine.api.app:create_app --factory --reload --port 8000

# Terminal 2: Start frontend
cd /home/jryan/projects/personal/confluence-engine/frontend
npm run dev
```

Open http://localhost:5173 — should see the dashboard with zone data.

**Step 8: Commit**

```bash
cd /home/jryan/projects/personal/confluence-engine
git add frontend/
git commit -m "feat: implement React dashboard with zone chart, table, and method weights

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

## Task 16: README + Final Integration Test

**Files:**
- Modify: `README.md`
- Create: `tests/test_integration.py`

**Step 1: Write integration test**

```python
# tests/test_integration.py
"""End-to-end: pipeline with real config, mocked data, full scoring."""
import pytest
from unittest.mock import MagicMock
from confluence_engine.engine.pipeline import Pipeline
from confluence_engine.models import ScoredZone


class TestIntegration:
    def test_full_pipeline_with_fixture_data(self, ohlcv_dict):
        mock_fetcher = MagicMock()
        mock_fetcher.fetch.return_value = ohlcv_dict

        pipeline = Pipeline(config_dir="config", fetcher=mock_fetcher)
        zones = pipeline.compute_zones("ES=F")

        assert len(zones) > 0
        assert all(isinstance(z, ScoredZone) for z in zones)

        # Should have zones from multiple methods
        all_methods = set()
        for z in zones:
            all_methods.update(z.zone.methods)
        assert len(all_methods) >= 2

        # Grades should be valid
        for z in zones:
            assert z.grade in ("A", "B", "C")

        # Sorted by score descending
        scores = [z.score for z in zones]
        assert scores == sorted(scores, reverse=True)

        print(f"\nIntegration test: {len(zones)} zones from {len(all_methods)} methods")
        for z in zones:
            print(f"  [{z.grade}] {z.zone.center_price:.2f} "
                  f"score={z.score:.1f} methods={z.zone.methods}")
```

**Step 2: Run full test suite**

```bash
uv run pytest -v
```

Expected: All tests pass.

**Step 3: Update README**

Write a proper README.md with project overview, quick start, architecture table, and usage instructions. Include the dashboard screenshot placeholder.

**Step 4: Commit**

```bash
git add README.md tests/test_integration.py
git commit -m "feat: add integration test and project README

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

**Step 5: Push to GitHub**

```bash
git push origin main
```

---

## Execution Summary

| Task | What | Commit |
|------|------|--------|
| 1 | Project scaffold (uv, configs, package) | `feat: scaffold project...` |
| 2 | Pydantic models (Level, Zone, ScoredZone) | `feat: add Pydantic data models...` |
| 3 | Method protocol + registry | `feat: add Method protocol...` |
| 4 | Standard Pivots method | `feat: implement Standard Pivots...` |
| 5 | Camarilla Pivots method | `feat: implement Camarilla pivots...` |
| 6 | Prior Session Levels method | `feat: implement Prior Session levels...` |
| 7 | VWAP Bands method | `feat: implement VWAP Bands...` |
| 8 | Zone clusterer | `feat: implement zone clustering...` |
| 9 | Zone scorer | `feat: implement zone scoring...` |
| 10 | Data fetcher + DuckDB cache | `feat: add DuckDB cache...` |
| 11 | Pipeline orchestrator | `feat: implement pipeline orchestrator...` |
| 12 | FastAPI REST API | `feat: add FastAPI REST API...` |
| 13 | CLI scanner script | `feat: add CLI daily scanner...` |
| 14 | React frontend scaffold | `feat: scaffold React frontend...` |
| 15 | Dashboard components | `feat: implement React dashboard...` |
| 16 | README + integration test | `feat: add integration test...` |

**Total: 16 tasks, ~16 commits, full vertical slice from data to dashboard.**
