# Confluence Engine — Definitive Tech Stack Specification

## Runtime, Languages, Databases, Infrastructure

---

## Decision Summary

| Decision | Choice | Rationale |
|---|---|---|
| **Primary Language** | Python 3.12+ | Data science ecosystem, your existing skills, fastest to MVP |
| **Actor Framework** | Ray 2.x | True distributed actors across machines, crash isolation, native Tailscale-friendly |
| **Message Bus** | Redis 7+ (Pub/Sub + Streams) | Near-real-time during market hours, simple ops, doubles as cache |
| **Primary Database** | DuckDB (local) → MotherDuck (cloud sync) | Analytical queries, window functions, zero-config, you already have it connected |
| **Time-Series Store** | DuckDB (Phase A-B), QuestDB (Phase C if needed) | Don't add infra until intraday tick ingestion demands it |
| **Feature Store** | Custom on DuckDB (point-in-time joins) | Feast is overkill at this scale; DuckDB's ASOF joins handle it natively |
| **API Layer** | FastAPI + uvicorn | Async, auto-docs, WebSocket support for alert push |
| **Frontend** | React 18 + TradingView lightweight-charts + shadcn/ui | Purpose-built financial charting, clean component library |
| **Config Format** | YAML (static priors) + JSON (live weights) | Human-readable, git-trackable, "files over weights" |
| **Deployment** | Tailscale mesh across your 3 machines | No cloud infra needed for MVP through Phase B |
| **Hot Path (future)** | Rust via PyO3 | Only if sub-ms computation becomes a bottleneck |

---

## Layer-by-Layer Architecture

### Layer 1: Data Ingestion

```
┌─────────────────────────────────────────────────────┐
│                   DATA LAYER                         │
│                                                     │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────┐  │
│  │ yfinance │  │  Alpaca   │  │  Polygon.io      │  │
│  │ (free)   │  │  (free)   │  │  ($29/mo later)  │  │
│  │ Daily+   │  │  Real-time│  │  Tick-level       │  │
│  └────┬─────┘  └────┬─────┘  └────────┬─────────┘  │
│       │              │                  │            │
│       ▼              ▼                  ▼            │
│  ┌──────────────────────────────────────────────┐   │
│  │         Unified Fetcher (Ray Actor)           │   │
│  │  - Normalizes all sources to common schema    │   │
│  │  - Handles rate limits and retries            │   │
│  │  - Caches to DuckDB on every fetch            │   │
│  │  - Falls back to cache if source fails        │   │
│  └──────────────────────────────────────────────┘   │
│                        │                             │
│                        ▼                             │
│  ┌──────────────────────────────────────────────┐   │
│  │              DuckDB (Local)                   │   │
│  │  Tables:                                      │   │
│  │    ohlcv_daily    (symbol, date, O, H, L, C, V)│  │
│  │    ohlcv_weekly   (aggregated)                 │   │
│  │    ohlcv_monthly  (aggregated)                 │   │
│  │    ohlcv_intraday (symbol, ts, O, H, L, C, V) │   │
│  │    social_traces  (trace lifecycle data)       │   │
│  │    zone_history   (computed zones + outcomes)  │   │
│  │    weight_history (point-in-time weight snaps) │   │
│  └──────────────────────────────────────────────┘   │
│                        │                             │
│                        ▼                             │
│              MotherDuck (cloud sync)                 │
│              - Buddy can query same data             │
│              - Historical archive                    │
│              - Shared dashboards later               │
└─────────────────────────────────────────────────────┘
```

**Python packages:**
```
yfinance>=0.2.36        # Daily/weekly/monthly OHLCV
alpaca-py>=0.21.0       # Real-time + intraday bars + paper trading
duckdb>=0.10.0          # Local analytical DB
motherduck>=0.1.0       # Cloud sync (when ready)
```

**Why DuckDB over Postgres/SQLite:**
DuckDB has native `ASOF JOIN` which is exactly what the feature store needs for point-in-time correctness. It also has window functions that make rolling computations (ATR, regime detection) trivial. And it's an in-process database — no server to run, no connection management, just `import duckdb`. For a system that needs to crunch analytical queries across millions of price rows with rolling windows, DuckDB will outperform SQLite by 10-100x and Postgres by 2-10x on these specific workloads, with zero ops burden.

---

### Layer 2: Computation Engine (Ray Actors)

```
┌─────────────────────────────────────────────────────────────┐
│                   RAY CLUSTER (Tailscale mesh)               │
│                                                             │
│   Desktop (Head Node)              P15v (Worker Node)       │
│   ┌───────────────────┐           ┌───────────────────┐     │
│   │  Engine Supervisor │           │  Social Supervisor │    │
│   │  ┌──────────────┐ │           │  ┌──────────────┐ │     │
│   │  │ DataActor    │ │           │  │ RedditActor  │ │     │
│   │  │ PivotActor   │ │           │  │ StockTwits   │ │     │
│   │  │ CamarillaAct │ │           │  │   Actor      │ │     │
│   │  │ FibActor     │ │           │  │ TraceDecay   │ │     │
│   │  │ VWAPActor    │ │           │  │   Actor      │ │     │
│   │  │ KeltnerActor │ │           │  │ NLPExtractor │ │     │
│   │  │ BollingerAct │ │           │  │   Actor      │ │     │
│   │  │ VolProfileAct│ │           │  └──────────────┘ │     │
│   │  │ MAClusterAct │ │           │                   │     │
│   │  │ PriorSessAct │ │           │  FlywheelActor    │     │
│   │  │ ATREnvActor  │ │           │  (end-of-day      │     │
│   │  └──────────────┘ │           │   processing)     │     │
│   │                   │           └───────────────────┘     │
│   │  ClustererActor   │                                     │
│   │  ScorerActor      │           T14 (Worker Node)         │
│   │  RegimeActor      │           ┌───────────────────┐     │
│   │                   │           │  AlertActor        │     │
│   └───────────────────┘           │  FastAPI server    │     │
│                                   │  React frontend    │     │
│                                   │  (what buddy sees) │     │
│                                   └───────────────────┘     │
└─────────────────────────────────────────────────────────────┘
```

**Ray Actor Implementation Pattern:**

```python
import ray
from abc import ABC, abstractmethod
from typing import List
import logging

@ray.remote(max_restarts=5, max_task_retries=3)
class MethodActor:
    """
    Base actor for level computation methods.
    
    Ray handles crash isolation natively:
    - max_restarts=5: Actor auto-restarts up to 5 times on crash
    - max_task_retries=3: Individual tasks retry on failure
    - If an actor exceeds max_restarts, supervisor is notified
    - Other actors continue running regardless
    
    This IS the Let It Crash pattern — we don't defend with
    try/except everywhere. We let actors fail and restart clean.
    """
    
    def __init__(self, config: dict):
        self.config = config
        self.enabled = config.get("enabled", True)
        self.weight = config.get("weight", 1.0)
        self.logger = logging.getLogger(self.__class__.__name__)
    
    def compute_levels(self, ohlcv: dict, timeframe: str) -> List[dict]:
        """
        Each method actor implements this.
        Returns: [{"price": float, "method": str, "timeframe": str,
                   "label": str, "temporal_origin": str}]
        """
        raise NotImplementedError
    
    def health_check(self) -> dict:
        """Supervisor calls this to check actor health."""
        return {
            "actor": self.__class__.__name__,
            "enabled": self.enabled,
            "weight": self.weight,
            "status": "healthy"
        }


@ray.remote
class EngSupervisor:
    """
    Supervision tree root. Monitors all method actors.
    If an actor dies beyond max_restarts, supervisor:
    1. Logs the failure
    2. Removes it from the active actor pool
    3. Continues producing zones from remaining actors
    4. Alerts the operator
    
    This is graceful degradation — the system gets slightly
    less informed but never crashes entirely.
    """
    
    def __init__(self, method_configs: dict):
        self.actors = {}
        self.dead_actors = []
        self._spawn_actors(method_configs)
    
    def _spawn_actors(self, configs):
        # Actor registry — maps method names to actor classes
        from methods import (
            PivotActor, CamarillaActor, FibonacciActor,
            VWAPActor, KeltnerActor, BollingerActor,
            VolumeProfileActor, MAClusterActor,
            PriorSessionActor, ATREnvelopeActor
        )
        registry = {
            "standard_pivots": PivotActor,
            "camarilla": CamarillaActor,
            "fibonacci": FibonacciActor,
            # ... etc
        }
        for name, config in configs.items():
            if config.get("enabled", True):
                actor_class = registry[name]
                self.actors[name] = actor_class.remote(config)
    
    async def compute_all_levels(self, ohlcv, timeframe):
        """
        Fan out to all healthy actors, collect results.
        Failed actors are skipped, not blocking.
        """
        futures = {}
        for name, actor in self.actors.items():
            futures[name] = actor.compute_levels.remote(ohlcv, timeframe)
        
        all_levels = []
        for name, future in futures.items():
            try:
                levels = ray.get(future, timeout=10)
                all_levels.extend(levels)
            except ray.exceptions.RayActorError:
                self.dead_actors.append(name)
                del self.actors[name]
                logging.warning(f"Actor {name} died. Continuing without it.")
            except ray.exceptions.GetTimeoutError:
                logging.warning(f"Actor {name} timed out. Skipping.")
        
        return all_levels
```

**Python packages:**
```
ray[default]>=2.9.0     # Distributed actor framework
pydantic>=2.5.0         # Data models and validation
pandas>=2.1.0           # DataFrame operations
numpy>=1.26.0           # Numerical computation
scipy>=1.12.0           # Clustering (DBSCAN, hierarchical)
pandas-ta>=0.3.14       # Technical indicators (ATR, ADX, Bollinger, etc.)
PyYAML>=6.0             # Config files
```

**Why Ray over alternatives:**

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| **Ray** | True actors, distributed by default, crash/restart built in, scales from laptop to cluster | Heavy dependency (~500MB), learning curve | **Winner** — solves the exact pattern we need |
| **Celery** | Battle-tested, simple task model | Not true actors, no supervision tree, awkward for stateful methods | Too simple for v2 |
| **Dramatiq** | Lighter Celery alternative | Same limitations as Celery | Same |
| **asyncio + mp** | Zero dependencies, full control | You build all supervision yourself, single-machine | Good for v1 only |
| **Elixir/BEAM** | Best actor model in existence | Completely different language, ecosystem, and mental model | Right pattern, wrong pragmatics |

**Ray cluster setup across Tailscale:**
```bash
# On Desktop (head node):
ray start --head --port=6379 --dashboard-port=8265

# On P15v (worker node, connected via Tailscale):
ray start --address='desktop-tailscale-ip:6379'

# On T14 (worker node):
ray start --address='desktop-tailscale-ip:6379'

# Every machine can now submit and run Ray actors
# Ray handles scheduling, serialization, and fault tolerance
```

---

### Layer 3: Message Bus (Redis)

```
┌─────────────────────────────────────────────────────────────┐
│                    REDIS 7+ (runs on Desktop)                │
│                                                             │
│   Pub/Sub Channels:                                         │
│   ┌──────────────────────────────────────────────────────┐  │
│   │  confluence:zones          New zones computed         │  │
│   │  confluence:alerts         Price approaching zone     │  │
│   │  confluence:regime         Regime change detected     │  │
│   │  confluence:outcomes       Zone outcome logged        │  │
│   │  confluence:weights        Weight update occurred     │  │
│   │  confluence:social         New social trace deposited │  │
│   │  confluence:health         Actor health status        │  │
│   └──────────────────────────────────────────────────────┘  │
│                                                             │
│   Redis Streams (ordered, persistent message log):          │
│   ┌──────────────────────────────────────────────────────┐  │
│   │  stream:price_ticks     Live price data from Alpaca   │  │
│   │  stream:zone_events     Full zone lifecycle events    │  │
│   │  stream:trade_journal   Trades logged by buddy        │  │
│   └──────────────────────────────────────────────────────┘  │
│                                                             │
│   Cache:                                                    │
│   ┌──────────────────────────────────────────────────────┐  │
│   │  cache:active_zones     Current session's live zones  │  │
│   │  cache:regime_state     Current regime classification │  │
│   │  cache:method_weights   Current live weights          │  │
│   └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

**Why Redis over ZeroMQ:**

Both work. But Redis gives you three things in one process: pub/sub messaging, persistent streams (ordered event log for the flywheel), and a cache layer (active zones, current regime state). With ZeroMQ you'd need a separate cache solution and you'd lose message persistence. Redis is one `apt install` and one config file.

**Message flow during market hours:**

```
1. Alpaca WebSocket pushes price ticks
   → DataActor publishes to stream:price_ticks

2. AlertActor subscribes to stream:price_ticks
   → Compares each tick against cache:active_zones
   → When price enters a zone's proximity band:
     publishes to confluence:alerts

3. FastAPI WebSocket server subscribes to confluence:alerts
   → Pushes alert to React frontend in <100ms

4. Regime detector runs every 5 minutes
   → Reads recent price data from DuckDB
   → If regime changed: publishes to confluence:regime
   → All actors with regime-dependent behavior react

5. Social trace actors publish to confluence:social
   → Scorer re-evaluates affected zones
   → Updated zones published to confluence:zones
```

**Python packages:**
```
redis>=5.0.0            # Redis client (sync + async)
hiredis>=2.3.0          # C-accelerated Redis parser
```

**Latency budget:**
```
Price tick received from Alpaca:          ~50ms
Published to Redis stream:                ~1ms
AlertActor processes + publishes alert:   ~5ms
FastAPI pushes via WebSocket:             ~2ms
React renders alert in UI:                ~16ms (one frame)
─────────────────────────────────────────────
Total end-to-end:                         ~75ms

That's well within "near-real-time during market hours."
```

---

### Layer 4: API + Frontend

**FastAPI Server (runs on T14):**

```python
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
import redis.asyncio as redis
import json

app = FastAPI(title="Confluence Engine API")

# REST endpoints for dashboard data
@app.get("/api/zones/{symbol}")
async def get_active_zones(symbol: str):
    """Current session's scored zones for a symbol."""
    pass

@app.get("/api/regime")
async def get_regime_state():
    """Current regime classification + method weight snapshot."""
    pass

@app.get("/api/flywheel/metrics")
async def get_flywheel_metrics():
    """Flywheel health: interest rate, method accuracy trends."""
    pass

@app.get("/api/weights")
async def get_live_weights():
    """Current method weights (the 'files over weights' state)."""
    pass

@app.put("/api/weights")
async def update_weights(weights: dict):
    """Manual weight override by trader (human-in-the-loop)."""
    pass

# WebSocket for real-time alerts
@app.websocket("/ws/alerts")
async def alert_stream(websocket: WebSocket):
    """
    Pushes zone proximity alerts to the React frontend.
    Subscribes to Redis confluence:alerts channel.
    """
    await websocket.accept()
    r = redis.Redis()
    pubsub = r.pubsub()
    await pubsub.subscribe("confluence:alerts")
    
    async for message in pubsub.listen():
        if message["type"] == "message":
            await websocket.send_json(json.loads(message["data"]))
```

**React Frontend Stack:**

```
Framework:        React 18 with Vite
Charting:         lightweight-charts (TradingView, MIT license)
Components:       shadcn/ui (Tailwind-based)
Data Viz:         Recharts (method weights, flywheel metrics)
State:            Zustand (lightweight, no Redux overhead)
WebSocket:        Native browser WebSocket API
Styling:          Tailwind CSS 3
```

**Dashboard Layout:**

```
┌─────────────────────────────────────────────────────────────┐
│  CONFLUENCE ENGINE                     Regime: RANGING  🟡   │
├──────────────────────────────────┬──────────────────────────┤
│                                  │  ACTIVE ZONES            │
│                                  │  ─────────────────────   │
│    [Price Chart]                 │  A  6850.2  (7 methods)  │
│    Candlesticks +                │  A  6812.5  (6 methods)  │
│    Zone Overlays                 │  B  6878.0  (4 methods)  │
│    (lightweight-charts)          │  B  6795.3  (4 methods)  │
│                                  │  C  6901.1  (2 methods)  │
│    A-zones: solid bands          │                          │
│    B-zones: dashed bands         │  CONTRIBUTING METHODS    │
│    C-zones: dotted (optional)    │  ─────────────────────   │
│                                  │  ● Camarilla    1.4      │
│                                  │  ● VWAP Bands   1.3      │
│                                  │  ● Vol Profile  1.5      │
│                                  │  ● Fibonacci    1.0      │
│                                  │  ○ Bollinger    0.4 ↓    │
├──────────────────────────────────┴──────────────────────────┤
│  METHOD ACCURACY (30-day rolling)          FLYWHEEL HEALTH  │
│  ┌─────────────────────────┐     ┌────────────────────────┐ │
│  │  [Recharts bar chart]   │     │  Interest Rate: 3.2d   │ │
│  │  Camarilla:  72% ████▊  │     │  Cycle Speed:   1.1d   │ │
│  │  VWAP:       68% ████▌  │     │  Accuracy Δ:   +2.1%   │ │
│  │  Fibonacci:  61% ████   │     │  Sessions:      47      │ │
│  │  Bollinger:  38% ██▊    │     │  Last update:   EOD     │ │
│  └─────────────────────────┘     └────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

**npm packages:**
```json
{
  "dependencies": {
    "react": "^18.2.0",
    "lightweight-charts": "^4.1.0",
    "recharts": "^2.10.0",
    "zustand": "^4.4.0",
    "lucide-react": "^0.263.1",
    "@radix-ui/react-*": "latest",
    "tailwindcss": "^3.4.0",
    "class-variance-authority": "^0.7.0"
  }
}
```

---

### Layer 5: Regime Detection (First Post-MVP Feature)

Since this is your first build after the core engine, here's the detailed spec:

```python
import ray
import pandas as pd
import pandas_ta as ta

@ray.remote(max_restarts=3)
class RegimeDetector:
    """
    The engine's autonomic nervous system.
    Classifies market regime and modulates method weights accordingly.
    
    Runs every 5 minutes during market hours.
    Publishes regime state to Redis confluence:regime channel.
    """
    
    REGIMES = {
        "trending": {
            "description": "Directional move with momentum",
            "method_bias": {
                "fibonacci": 1.4, "ma_cluster": 1.3,
                "atr_envelopes": 1.2, "camarilla": 1.0,
                "vwap_bands": 0.8, "bollinger": 0.6,
                "volume_profile": 1.0, "standard_pivots": 0.9,
                "prior_session": 1.0, "keltner": 0.9,
            },
            "zone_width_multiplier": 1.2,
        },
        "ranging": {
            "description": "Oscillating between levels",
            "method_bias": {
                "vwap_bands": 1.4, "bollinger": 1.3,
                "standard_pivots": 1.2, "camarilla": 1.1,
                "volume_profile": 1.3, "keltner": 1.1,
                "fibonacci": 0.7, "ma_cluster": 0.8,
                "atr_envelopes": 0.8, "prior_session": 1.0,
            },
            "zone_width_multiplier": 0.9,
        },
        "volatile": {
            "description": "Expanded range, high ATR",
            "method_bias": {
                "prior_session": 1.4, "camarilla": 1.3,
                "atr_envelopes": 1.3, "volume_profile": 1.2,
                "vwap_bands": 1.0, "fibonacci": 1.0,
                "standard_pivots": 0.9, "keltner": 0.8,
                "bollinger": 0.7, "ma_cluster": 0.6,
            },
            "zone_width_multiplier": 1.6,
        },
        "compressed": {
            "description": "Squeeze building, low ATR",
            "method_bias": {
                "bollinger": 1.4, "keltner": 1.4,
                "vwap_bands": 1.1, "standard_pivots": 1.0,
                "camarilla": 1.0, "fibonacci": 1.0,
                "volume_profile": 1.0, "ma_cluster": 1.0,
                "prior_session": 0.9, "atr_envelopes": 0.8,
            },
            "zone_width_multiplier": 0.7,
        },
    }
    
    def classify(self, ohlcv_df: pd.DataFrame) -> dict:
        """
        Input: 20+ bars of OHLCV data
        Output: {regime, confidence, indicators, method_bias}
        """
        df = ohlcv_df.copy()
        
        # Core indicators
        adx = ta.adx(df["high"], df["low"], df["close"], length=14)
        atr = ta.atr(df["high"], df["low"], df["close"], length=14)
        bb = ta.bbands(df["close"], length=20, std=2)
        
        adx_val = adx["ADX_14"].iloc[-1]
        atr_val = atr.iloc[-1]
        atr_mean = atr.rolling(20).mean().iloc[-1]
        atr_ratio = atr_val / atr_mean if atr_mean > 0 else 1.0
        bb_width = (bb["BBU_20_2.0"].iloc[-1] - bb["BBL_20_2.0"].iloc[-1]) / df["close"].iloc[-1]
        bb_width_mean = ((bb["BBU_20_2.0"] - bb["BBL_20_2.0"]) / df["close"]).rolling(20).mean().iloc[-1]
        bb_ratio = bb_width / bb_width_mean if bb_width_mean > 0 else 1.0
        
        # Classification logic
        if atr_ratio > 1.5:
            regime = "volatile"
            confidence = min(atr_ratio / 2.0, 1.0)
        elif bb_ratio < 0.7 and adx_val < 20:
            regime = "compressed"
            confidence = 1.0 - bb_ratio
        elif adx_val > 25:
            regime = "trending"
            confidence = min(adx_val / 50.0, 1.0)
        else:
            regime = "ranging"
            confidence = 1.0 - (adx_val / 25.0)
        
        return {
            "regime": regime,
            "confidence": round(confidence, 3),
            "indicators": {
                "adx": round(adx_val, 2),
                "atr_ratio": round(atr_ratio, 3),
                "bb_width_ratio": round(bb_ratio, 3),
            },
            "method_bias": self.REGIMES[regime]["method_bias"],
            "zone_width_multiplier": self.REGIMES[regime]["zone_width_multiplier"],
        }
```

**How regime feeds into scoring:**

```
effective_weight[method] = (
    base_weight[method]           # From config (human priors)
  × flywheel_adjustment[method]   # From outcome learning
  × regime_bias[method]           # From regime detector
)

# Example: Bollinger in a trending market
effective_weight["bollinger"] = 0.8 × 1.0 × 0.6 = 0.48
# It's heavily suppressed because Bollinger mean-reversion
# signals fail during trends.

# Example: VWAP in a ranging market
effective_weight["vwap_bands"] = 1.3 × 1.1 × 1.4 = 2.002
# It's heavily boosted because VWAP bands define the
# oscillation boundaries in a range.
```

---

## Infrastructure Map (Your Machines)

```
┌──────────────────────────────────────────────────────────────────┐
│                        TAILSCALE MESH                             │
│                                                                  │
│  ┌────────────────────┐                                          │
│  │   DESKTOP          │  Role: HEAD NODE (the brainstem)         │
│  │   (most CPU/RAM)   │  Runs: Ray head, Redis, DuckDB          │
│  │                    │        All method actors                 │
│  │   Ray head node    │        Clusterer, Scorer, Regime actor   │
│  │   Redis 7          │                                          │
│  │   DuckDB primary   │  Rationale: Heaviest computation.        │
│  │                    │  Level calculation, clustering, and       │
│  │   100.x.x.1       │  scoring are CPU-bound.                  │
│  └────────┬───────────┘                                          │
│           │ Tailscale                                            │
│  ┌────────┴───────────┐                                          │
│  │   THINKPAD P15v    │  Role: WORKER NODE (the cortex)          │
│  │   (GPU available)  │  Runs: Ray worker, Social actors         │
│  │                    │        Flywheel actor                    │
│  │   Ray worker node  │        NLP extraction (spaCy)           │
│  │   Social scrapers  │                                          │
│  │   Flywheel logic   │  Rationale: Social scraping and NLP      │
│  │                    │  are I/O-bound + some GPU for NLP.       │
│  │   100.x.x.2       │  Flywheel runs EOD, not latency-critical.│
│  └────────┬───────────┘                                          │
│           │ Tailscale                                            │
│  ┌────────┴───────────┐                                          │
│  │   THINKPAD T14     │  Role: EDGE NODE (the sensory interface) │
│  │   (most portable)  │  Runs: Ray worker, FastAPI, React dev    │
│  │                    │        Alert actor                       │
│  │   Ray worker node  │        WebSocket server                  │
│  │   FastAPI + uvicorn│                                          │
│  │   React frontend   │  Rationale: This is what your buddy      │
│  │   Alert actor      │  actually looks at. Portable so he can   │
│  │                    │  take it to his trading desk.            │
│  │   100.x.x.3       │                                          │
│  └────────────────────┘                                          │
│                                                                  │
│  NOTE: For MVP/v1, ALL of this runs on the Desktop alone.        │
│  The multi-machine topology is an evolution, not a prerequisite.  │
│  Ray makes this transition seamless — same code, just add        │
│  `ray start --address` on additional machines.                   │
└──────────────────────────────────────────────────────────────────┘
```

---

## Dependency Installation (Complete)

```bash
# ── Core Engine ──
pip install \
  ray[default]>=2.9.0 \
  duckdb>=0.10.0 \
  yfinance>=0.2.36 \
  alpaca-py>=0.21.0 \
  pandas>=2.1.0 \
  numpy>=1.26.0 \
  scipy>=1.12.0 \
  pandas-ta>=0.3.14 \
  pydantic>=2.5.0 \
  pyyaml>=6.0

# ── Message Bus ──
pip install \
  redis>=5.0.0 \
  hiredis>=2.3.0

# ── API Layer ──
pip install \
  fastapi>=0.109.0 \
  uvicorn[standard]>=0.27.0 \
  websockets>=12.0

# ── Visualization ──
pip install \
  plotly>=5.18.0

# ── Social Layer (Phase C) ──
pip install \
  praw>=7.7.0 \
  spacy>=3.7.0 \
  requests-html>=0.10.0

# ── Backtesting ──
pip install \
  vectorbt>=0.26.0

# ── Redis Server (system-level) ──
sudo apt install redis-server
# or
brew install redis

# ── Frontend ──
npm create vite@latest confluence-ui -- --template react
cd confluence-ui
npm install lightweight-charts recharts zustand lucide-react
npx shadcn-ui@latest init
```

---

## Configuration Files

### methods.yaml (human priors — checked into git)
```yaml
# These are your starting beliefs about method reliability.
# The flywheel will adjust them over time, but these are
# the baseline the system returns to if you reset.

standard_pivots:
  enabled: true
  base_weight: 1.0
  timeframes: [daily, weekly, monthly]

camarilla:
  enabled: true
  base_weight: 1.2         # Starting higher — likely closest to QuantPivots
  timeframes: [daily, weekly]

fibonacci:
  enabled: true
  base_weight: 1.0
  lookback_swings: 3
  levels: [0.236, 0.382, 0.5, 0.618, 0.786]
  timeframes: [daily, weekly]

vwap_bands:
  enabled: true
  base_weight: 1.3         # Institutional standard
  std_devs: [1, 2, 3]
  timeframes: [intraday]

keltner:
  enabled: true
  base_weight: 0.8
  ema_period: 21
  atr_multiplier: 1.5
  timeframes: [daily]

bollinger:
  enabled: true
  base_weight: 0.8
  period: 20
  std_dev: 2
  timeframes: [daily]

volume_profile:
  enabled: true
  base_weight: 1.5         # Represents actual traded interest
  lookback_days: 20
  timeframes: [daily]

ma_cluster:
  enabled: true
  base_weight: 0.7         # Lower — correlated with each other
  sma_periods: [20, 50, 100, 200]
  ema_periods: [8, 21]
  diversity_family: "moving_average"
  timeframes: [daily]

prior_session:
  enabled: true
  base_weight: 1.0
  sessions: [prior_day, prior_week, prior_month]
  timeframes: [daily]

atr_envelopes:
  enabled: true
  base_weight: 0.6
  atr_period: 14
  multipliers: [1, 2, 3]
  timeframes: [daily]
```

### weights.json (live weights — modified by flywheel, NOT in git)
```json
{
  "_meta": {
    "last_updated": "2026-03-06T16:30:00Z",
    "sessions_trained": 0,
    "current_regime": "unknown",
    "flywheel_interest_rate_days": null
  },
  "standard_pivots": 1.0,
  "camarilla": 1.2,
  "fibonacci": 1.0,
  "vwap_bands": 1.3,
  "keltner": 0.8,
  "bollinger": 0.8,
  "volume_profile": 1.5,
  "ma_cluster": 0.7,
  "prior_session": 1.0,
  "atr_envelopes": 0.6
}
```

### homeostasis.yaml (self-regulation parameters)
```yaml
zone_width:
  base_multiplier: 0.15    # zone_width = ATR(14) * this
  min_multiplier: 0.05
  max_multiplier: 0.40

weight_bounds:
  min: 0.2                 # No method drops below 0.2
  max: 3.0                 # No method exceeds 3.0
  learning_rate: 0.05      # Per-session weight adjustment step

grade_distribution:
  target_a_pct: 0.12       # Target 12% A-grade zones
  target_b_pct: 0.30       # Target 30% B-grade zones
  calibration_window: 20   # Recalibrate thresholds every 20 sessions

circuit_breakers:
  method_accuracy_floor: 0.30   # Auto-disable below 30% accuracy
  method_disable_sessions: 10   # Over this many sessions
  zone_width_alarm: 2.0         # Alert if zone_width > 2x normal
  unanimous_agreement_flag: true # Flag when all methods agree (suspicious)
```

---

## What Gets Built When

```
WEEK    WHAT                              TECH TOUCHED
────    ────                              ────────────
1-2     Data fetcher + DuckDB + 4 core    Python, yfinance, DuckDB,
        methods (Pivots, Camarilla,       pandas-ta
        Prior Session, MA Cluster)
        Basic plotly visualization

3-4     Remaining 6 methods +             scipy (clustering),
        Clusterer + Scorer                pydantic (zone model)
        Zone heatmap

5-6     Backtest runner                   vectorbt or custom,
        Grade-stratified performance      DuckDB analytical queries

7-8     Regime Detector                   pandas-ta (ADX, ATR, BB),
        Adaptive method weighting         YAML/JSON config,
        Homeostatic parameters            Ray actors begin

9-10    Ray actor migration               ray, Redis,
        Redis pub/sub + streams           redis-py
        Multi-machine topology

11-12   FastAPI + WebSocket alerts         FastAPI, uvicorn,
        React dashboard MVP               React, lightweight-charts,
        Zone overlay on live chart         Recharts, shadcn/ui

13-14   Social trace system               praw, spaCy,
        Stigmergic dynamics               Redis (trace storage),
        Flywheel (outcome logger +        DuckDB (feature store)
        weight updater)
```
