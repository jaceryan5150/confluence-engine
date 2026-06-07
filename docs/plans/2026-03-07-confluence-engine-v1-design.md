# Confluence Engine v1 MVP Design

**Date:** 2026-03-07
**Status:** Approved
**Author:** Jace + Claude

---

## Executive Summary

A multi-method price level aggregation system that identifies high-probability support/resistance zones by detecting convergence across independent technical methodologies. Built to replace a $397 proprietary indicator (QuantPivots) with a transparent, configurable, open-source engine that computes 10 methods, clusters nearby levels into zones, and scores them by confluence density.

The MVP delivers a vertical slice: 4 core methods through the full stack (data fetch, compute, cluster, score, API, dashboard) into the hands of a daily ES/NQ futures trader for validation. Remaining methods are additive.

---

## Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Business model | Open-core (MIT engine, paid premium) | Transparency is the differentiator vs. black-box indicators |
| Primary user | Trading buddy (ES/NQ futures, daily workflow) | Real validation from a real trader before generalizing |
| MVP scope | v1 static engine only | Ship fast, validate, layer v2 biomimetic features later |
| Build approach | Vertical slice | 4 methods end-to-end beats 10 methods with no UI |
| Actor framework | Plain Python (no Ray for v1) | Batch pipeline doesn't need distributed actors yet |
| Output format | Web dashboard (FastAPI + React) | Feels like a product, not a script |
| Data freshness | REST API, no WebSockets | Recompute button, not real-time push |
| Package mgmt | uv + pyproject.toml | Modern, fast, good contributor DX |
| Data sources | yfinance + Alpaca | Higher TFs from yfinance, intraday from Alpaca for real VWAP |
| Database | DuckDB (local) | ASOF joins, window functions, zero-config, analytical queries |
| License | MIT | Maximum adoption for open-core |

---

## Project Structure

```
confluence-engine/
├── pyproject.toml
├── .env.example
├── .gitignore
├── README.md
├── CLAUDE.md
│
├── config/
│   ├── methods.yaml            # Method configs (human-editable priors)
│   ├── symbols.yaml            # Watchlist (ES=F, NQ=F)
│   └── weights.json            # Live weights (starts as copy of base_weights)
│
├── src/
│   └── confluence_engine/
│       ├── __init__.py
│       ├── models.py           # Pydantic: Level, Zone, ScoredZone, OHLCV
│       │
│       ├── data/
│       │   ├── __init__.py
│       │   ├── fetcher.py      # yfinance + Alpaca, normalized OHLCV output
│       │   └── cache.py        # DuckDB write-through cache
│       │
│       ├── methods/
│       │   ├── __init__.py
│       │   ├── base.py         # Method Protocol
│       │   ├── registry.py     # Config-driven method discovery
│       │   ├── standard_pivots.py
│       │   ├── camarilla.py
│       │   ├── prior_session.py
│       │   └── vwap_bands.py
│       │
│       ├── engine/
│       │   ├── __init__.py
│       │   ├── clusterer.py    # ATR-adaptive density clustering
│       │   ├── scorer.py       # Confluence scoring + grading
│       │   └── pipeline.py     # Orchestrates fetch -> compute -> cluster -> score
│       │
│       └── api/
│           ├── __init__.py
│           ├── app.py          # FastAPI app factory
│           └── routes.py       # REST endpoints
│
├── frontend/
│   ├── package.json
│   ├── src/
│   │   ├── App.tsx
│   │   ├── components/
│   │   │   ├── ZoneChart.tsx
│   │   │   ├── ZoneTable.tsx
│   │   │   └── MethodWeights.tsx
│   │   └── services/
│   │       └── api.ts
│   └── index.html
│
├── tests/
│   ├── test_methods/
│   ├── test_clusterer.py
│   ├── test_scorer.py
│   └── test_pipeline.py
│
├── notebooks/
│   └── 01_method_validation.ipynb
│
├── docs/
│   └── plans/
│
└── scripts/
    └── daily_scan.py
```

---

## Data Models

### Level (output of every method)

```python
class Level(BaseModel):
    price: float
    method: str              # "camarilla", "standard_pivots", etc.
    label: str               # "H3", "R1", "PDH", "VWAP+1s"
    timeframe: str           # "daily", "weekly", "monthly", "intraday"
    direction: str           # "support", "resistance", "neutral"
    temporal_origin: str     # Date of input data
    weight: float            # base_weight from config
```

### Zone (output of clusterer)

```python
class Zone(BaseModel):
    center_price: float      # Weighted center of member levels
    width: float             # ATR-adaptive zone width
    levels: list[Level]
    method_count: int
    methods: list[str]
    timeframes: list[str]
```

### ScoredZone (output of scorer)

```python
class ScoredZone(BaseModel):
    zone: Zone
    score: float
    grade: str               # "A", "B", "C"
    method_diversity: float
    timeframe_weight: float
    freshness: float
```

### Method Protocol

```python
class Method(Protocol):
    name: str
    family: str              # "pivot", "envelope", "moving_average", "volume"

    def compute_levels(
        self, ohlcv: dict[str, pd.DataFrame], timeframe: str
    ) -> list[Level]: ...
```

The `family` field drives diversity scoring. Three moving averages clustering together score lower than a pivot + a fib + a VWAP at the same price.

---

## Scoring Formula

```
score = (
    method_count * 1.0
  + method_diversity_bonus * 1.5    # unique families / total methods
  + timeframe_weight * 2.0          # monthly=3, weekly=2, daily=1, intraday=0.5
  + freshness * 0.5                 # untested zones get a boost
)

A >= 8.0 | B >= 5.0 | C < 5.0
```

---

## Data Pipeline

### Dual Source Strategy

| Source | Timeframes | Why |
|--------|-----------|-----|
| yfinance | daily, weekly, monthly | Free, no auth, good for higher TFs |
| Alpaca | 1min, 5min (intraday) | Free with account, accurate VWAP, real volume |

### Fetch Flow

1. Check DuckDB cache for freshness
2. If stale: fetch from appropriate source
3. Normalize to common OHLCV schema
4. Write-through to DuckDB
5. Return to method

### DuckDB Schema

```sql
CREATE TABLE ohlcv (
    symbol    VARCHAR,
    timeframe VARCHAR,
    ts        TIMESTAMP,
    open      DOUBLE,
    high      DOUBLE,
    low       DOUBLE,
    close     DOUBLE,
    volume    BIGINT,
    PRIMARY KEY (symbol, timeframe, ts)
);

CREATE TABLE zones (
    id            VARCHAR,
    symbol        VARCHAR,
    computed_at   TIMESTAMP,
    center_price  DOUBLE,
    width         DOUBLE,
    score         DOUBLE,
    grade         VARCHAR,
    method_count  INTEGER,
    methods       VARCHAR,
    levels        VARCHAR
);
```

---

## Engine Pipeline

```
1. FETCH   → yfinance (higher TFs) + Alpaca (intraday)
2. COMPUTE → Method registry loads enabled methods, each returns list[Level]
3. CLUSTER → Sort by price, group within ATR-adaptive zone_width
4. SCORE   → method_count + diversity + timeframe_weight + freshness → grade
5. RETURN  → list[ScoredZone] sorted by score
```

Clustering uses weighted average for zone center (weighted by method base_weight), pulling the center toward higher-confidence levels.

---

## API Layer

```
GET  /api/zones/{symbol}        → Scored zones for symbol
GET  /api/methods               → Current method configs and weights
POST /api/recompute/{symbol}    → Force fresh fetch + recompute
```

### Response Shape

```json
{
  "zones": [
    {
      "center_price": 6850.2,
      "width": 3.4,
      "score": 9.2,
      "grade": "A",
      "method_count": 4,
      "methods": ["camarilla", "vwap_bands", "standard_pivots", "prior_session"],
      "timeframes": ["daily", "weekly"],
      "levels": [
        { "price": 6850.0, "method": "camarilla", "label": "H3", "timeframe": "daily" }
      ]
    }
  ],
  "meta": {
    "symbol": "ES=F",
    "computed_at": "2026-03-07T08:15:00Z",
    "methods_active": 4,
    "zone_width": 3.4
  }
}
```

No auth for v1 (local/Tailscale only).

---

## Frontend Dashboard

React 18 + Vite + TypeScript. Three panels:

1. **Price chart** — lightweight-charts (TradingView) with zone overlays. A-grade = solid green bands, B-grade = dashed yellow, C-grade hidden by default.
2. **Zone table** — Scored zones with expandable method breakdown. Click to see contributing levels.
3. **Method weights** — Current weight display for each active method.

Controls: symbol selector (ES=F, NQ=F), recompute button, dark/light mode toggle.

Stack: Tailwind CSS, shadcn/ui, Zustand for state. Dark mode default.

---

## Testing Strategy

| Layer | Approach |
|-------|----------|
| Methods | Unit tests with fixture OHLCV. Known H/L/C → assert exact pivot prices. |
| Clusterer | Synthetic levels at known prices. Assert cluster count and membership. |
| Scorer | Known zone compositions → assert correct grades. |
| Pipeline | Integration test with cached data. Assert zones returned, sorted, graded. |
| API | FastAPI TestClient. Assert status codes and response schema. |

**Key validation test:** Compare Camarilla output against buddy's QuantPivots screenshots with known levels. Assert within 1-2 ticks.

Framework: pytest + pytest-asyncio. Frontend: manual testing for v1.

---

## Open-Core Strategy

### Open Source (MIT)

- All 10 methods, clustering, scoring pipeline
- CLI scanner, DuckDB caching, config system
- Basic FastAPI + dashboard

### Premium (future, separate distribution)

- Regime detection + adaptive weights
- Flywheel (self-improving weights from outcomes)
- Social trace layer (stigmergic dynamics)
- Real-time WebSocket alerts
- Multi-user hosted dashboard
- Historical backtest reports

### Architecture Implications

- Clean interfaces between components (premium extends, doesn't fork)
- Method registry is plugin-friendly
- Scoring pipeline accepts optional enrichers
- All config in external files

---

## Sprint Plan

### Sprint 1: Vertical Slice (target: 2 weeks)

4 methods (Camarilla, Standard Pivots, Prior Session, VWAP Bands) through the full stack:
data fetch → compute → cluster → score → FastAPI → React dashboard with zone overlays.

**Milestone:** Buddy opens dashboard, sees scored zones for ES, compares to QuantPivots.

### Sprint 2: Full Method Suite

Add remaining 6 methods: Fibonacci, Keltner, Bollinger, MA Cluster, Volume Profile, ATR Envelopes.

**Milestone:** All 10 methods contributing to zone scoring.

### Sprint 3: Backtesting + Validation

Historical zone computation, price reaction analysis, grade-stratified performance.

**Milestone:** Statistical evidence that A-grade zones outperform.

---

## What v1 Does NOT Include

- Ray actors (plain Python)
- Redis message bus
- WebSocket real-time alerts
- Regime detection / adaptive weights
- Flywheel / self-improving weights
- Social trace layer
- Temporal binding
- Authentication
- Multi-user support

All of these are v2+ features that layer onto this foundation.
