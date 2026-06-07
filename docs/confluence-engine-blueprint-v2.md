# Confluence Engine v2: Biomimetic Market Intelligence System

## Architecture Blueprint v2.0 — Informed by the AI-Native Design Matrix

---

## What Changed from v1 and Why

v1 treated the Confluence Engine as a **static computation pipeline**: compute levels, cluster them, score them, display them. It works, and it's the right MVP. But it's fundamentally a dead system — it doesn't learn, it doesn't adapt, it doesn't self-regulate, and it doesn't close the loop between outcomes and method selection.

The Design Matrix exposes five structural upgrades that transform the engine from a calculator into a **living system**. These aren't cosmetic — they change the architecture.

| v1 (Static Pipeline) | v2 (Biomimetic System) | Pattern Source |
|---|---|---|
| Fixed method weights in YAML | Weights that drift based on regime and outcome data | Homeostatic Self-Regulation |
| Zone scoring is compute-once | System predicts zone outcomes, then learns from prediction error | Active Inference (Free Energy Principle) |
| Social layer bolted on in Phase 2 | Social signals modeled as stigmergic traces with decay, integrated from the start | Stigmergic Coordination |
| Backtesting is a separate phase | Outcomes feed back into method weighting continuously (flywheel) | Self-Improving Data Loops |
| All methods run or don't | Methods are fault-isolated actors; one crashing doesn't kill the engine | Fault-Isolated Modularity (Let It Crash) |
| Confluence = price proximity only | Confluence = price proximity × temporal alignment × method diversity | The Binding Problem |

---

## The Five Upgrades in Detail

### Upgrade 1: Active Inference Engine (replacing static scoring)

**Matrix Pattern:** Free Energy Principle — all adaptive systems minimize prediction error.

v1 computes zones and scores them. v2 goes further: the system maintains a **generative model** of market structure that *predicts* where high-probability zones will form and what will happen when price reaches them. Then it measures prediction error against actual outcomes and updates.

This maps directly to the Active Inference protocol from the matrix:

```
ACTIVE INFERENCE MAPPING → CONFLUENCE ENGINE

Protocol (Generative Model):
  "Price tends to reverse at zones where N+ independent methods converge,
   weighted by timeframe and regime. The reversal probability increases
   with method diversity and social reinforcement."

Subspace (Ontology):
  Entities: Zones, Methods, Timeframes, Regimes, Social Traces
  Relationships: Zone ← contributed_by → Method
                  Zone ← validated_by → Outcome
                  Method ← weighted_by → Regime
                  Zone ← reinforced_by → Social Trace

Scaffold (Working Memory / Situation Awareness):
  Current active zones with scores
  Current regime classification (trending/ranging/volatile/compressed)
  Rolling method accuracy by regime
  Recent social trace density

Tools (Affordances):
  Compute levels from any method
  Cluster into zones
  Score by confluence
  Fire alerts
  Log outcomes
  Adjust weights

Error Protocol (Learning Rule):
  When a zone outcome contradicts prediction:
    1. Identify which methods contributed to the zone
    2. Reduce weight of methods that contributed to false zones
    3. Increase weight of methods that contributed to true zones
    4. Update regime classifier if regime has shifted
    5. Write updated weights to config (files over weights)

"Files Over Weights":
  Method weights stored in a YAML/JSON file, not in a trained model.
  Updated by the error protocol after each outcome.
  Adaptation at the speed of file write, not gradient descent.
  Human-readable. Your buddy can open the file and see WHY the
  system now trusts Camarilla more than Bollinger in ranging markets.
```

**Why this matters:** v1 treats all market conditions the same. v2 recognizes that Fibonacci levels might dominate in trending markets while VWAP bands dominate in range-bound markets. The system learns which methods to trust *in the current context* — and it does so transparently, not as a black-box ML model.

---

### Upgrade 2: Homeostatic Self-Regulation (adaptive parameters)

**Matrix Pattern:** Autonomic nervous system maintains setpoints despite perturbation.

In v1, parameters like `zone_width`, method weights, and scoring thresholds are static configs. In v2, these become **homeostatic variables** with setpoints that self-regulate based on market conditions.

```
HOMEOSTATIC VARIABLES

zone_width:
  setpoint: ATR(14) * 0.15
  regulation: When VIX spikes, zone_width widens automatically.
              When VIX compresses, zone_width tightens.
              The system doesn't need to be told — it maintains
              "appropriate granularity" the way your pupils adjust to light.

method_weights:
  setpoint: Initial config values (human-defined priors)
  regulation: Rolling 20-session outcome tracking per method.
              Methods that produced zones with >60% reversal rate
              get boosted. Methods below 40% get dampened.
              Weights are bounded — no method can go below 0.2 or
              above 3.0 (prevents runaway positive feedback).

grade_thresholds:
  setpoint: A >= 8.0, B >= 5.0
  regulation: If >40% of zones are grading A, thresholds are too loose.
              If <5% of zones grade A, thresholds are too tight.
              System adjusts to maintain a target distribution
              (~10-15% A-grade, ~30% B-grade, ~55% C-grade).
              This is Le Chatelier's principle: the system resists
              displacement from its "right" selectivity.

CIRCUIT BREAKERS (perturbation limits):
  If method accuracy drops below 30% over 10 sessions → auto-disable
  If zone_width exceeds 2x normal → flag regime change, alert human
  If all methods agree (suspiciously high confluence) → flag potential
    false signal (when everything agrees, nobody is thinking independently)
```

**Why this matters:** Markets change regimes. A system with fixed parameters will perform well in one regime and terribly in another. Homeostatic regulation means the system continuously adjusts to maintain its own effectiveness — like a thermostat, not a space heater.

---

### Upgrade 3: Stigmergic Social Layer (from bolt-on to architecture)

**Matrix Pattern:** Ant colonies coordinate via pheromone trails — no central controller, no direct communication. Agents modify the shared environment, and other agents respond to those modifications.

v1 treated social data as a Phase 2 add-on. v2 recognizes that social signals are **stigmergic traces** — they modify the shared informational environment that all market participants respond to. This changes how we model them.

```
STIGMERGIC TRACE MODEL

A social signal is a pheromone deposit:
{
  price_level: 6850,
  instrument: "ES",
  source: "twitter",
  author_credibility: 0.7,      # historical accuracy
  timestamp: "2026-03-06T14:30:00Z",
  decay_rate: 0.85,              # loses 15% strength per day
  reinforcement_count: 1,        # how many others echoed this level
  direction: "resistance"
}

TRACE DYNAMICS:
  - Fresh trace: Full strength at deposit time
  - Decay: Strength *= decay_rate each day (like pheromone evaporation)
  - Reinforcement: When another source mentions the same level (within
    zone_width), reinforcement_count++ and strength resets to peak
    (like ants reinforcing a path)
  - Extinction: When strength drops below threshold, trace is removed
  - Convergence signal: When multiple independent traces cluster at
    the same price zone, that zone gains stigmergic reinforcement

WHY THIS IS DIFFERENT FROM v1's SOCIAL BOOST:
  v1: social_boost = mention_count * 0.1 + ...  (static formula)
  v2: Social traces are dynamic objects with lifecycles. They
      strengthen with reinforcement and weaken with time.
      A level that 50 people mentioned last month but nobody
      mentions now is WEAKER than a level 3 credible traders
      mentioned today. v1 can't express that. v2 can.

INTEGRATION WITH CALCULATED ZONES:
  Stigmergic traces don't just boost zone scores — they participate
  in clustering. A social trace at 6852 and a Camarilla level at
  6850 cluster together. The social trace is treated as an 11th
  "method" with its own weight in the scoring formula.
```

**Why this matters:** Markets are stigmergic systems. Price itself is a pheromone trail. Social media levels are secondary trails. Modeling them with decay and reinforcement dynamics captures the *temporal structure* of social conviction, not just its magnitude.

---

### Upgrade 4: The Flywheel (closing the loop)

**Matrix Pattern:** Observe → Model → Act → Outcome → Feedback → (loop). Hebbian learning at system scale.

v1 has a backtesting phase but no continuous learning loop. v2 builds the flywheel as a first-class architectural component.

```
THE CONFLUENCE ENGINE FLYWHEEL

    ┌─────────────────────────────────────────────────┐
    │                                                 │
    │   ┌──────────┐    ┌──────────┐    ┌──────────┐  │
    │   │ COMPUTE  │───▶│  SCORE   │───▶│  ALERT   │  │
    │   │ Levels   │    │  Zones   │    │  Trader  │  │
    │   └──────────┘    └──────────┘    └──────────┘  │
    │        ▲                               │        │
    │        │                               ▼        │
    │   ┌──────────┐                   ┌──────────┐   │
    │   │  UPDATE  │◀──────────────────│  LOG     │   │
    │   │  Weights │    Feedback       │  Outcome │   │
    │   └──────────┘                   └──────────┘   │
    │                                                 │
    │   Each cycle strengthens pathways that led to   │
    │   good outcomes (Hebbian) and weakens those     │
    │   that didn't (anti-Hebbian).                   │
    │                                                 │
    │   Interest rate = how fast a single outcome     │
    │   propagates into changed system behavior.      │
    │   Target: same-day update. Not weekly. Not      │
    │   monthly. The competitive clock speed IS the   │
    │   flywheel speed.                               │
    └─────────────────────────────────────────────────┘

IMPLEMENTATION:

1. OBSERVE: Compute zones for today's session (all methods)
2. MODEL: Score zones using current method weights + regime + social traces
3. ACT: Surface A-grade and B-grade zones to the trader
4. OUTCOME: After session, classify each zone:
   - REVERSAL: Price touched zone and reversed ≥ 1 ATR
   - BREAKOUT: Price sliced through zone without meaningful reaction
   - UNTESTED: Price never reached the zone
   - CHOP: Price oscillated around the zone with no clean signal
5. FEEDBACK: Update method weights via error protocol
   - Methods contributing to REVERSAL zones: weight += learning_rate
   - Methods contributing to BREAKOUT zones: weight -= learning_rate
   - UNTESTED and CHOP: no update (insufficient signal)
6. PERSIST: Write updated weights to config file (files over weights)

FEATURE STORE INTEGRATION (preventing temporal leakage):
  Every computed zone is timestamped with a point-in-time marker.
  Backtests MUST use point-in-time joins — you can only score a zone
  using method weights that existed BEFORE the zone was computed.
  This prevents the system from "learning" using future information.
  (This is the single most common backtesting sin, and the matrix
  calls it out explicitly.)

COMPOUND INTEREST METRIC:
  Track the "interest rate" of the flywheel:
  - How many sessions until a method weight change measurably
    improves zone accuracy?
  - If this number is decreasing over time, the flywheel is
    accelerating. If increasing, something is degrading the
    learning signal.
```

**Why this matters:** Without the flywheel, the Confluence Engine is a tool. With it, it's a *system that gets smarter over time*. The difference between a calculator and a brain is the feedback loop.

---

### Upgrade 5: Temporal Binding (solving the Confluence Engine's "Binding Problem")

**Matrix Pattern:** The brain's binding problem — how do distributed cortical regions produce unified perception? Solution: temporal synchrony (gamma oscillations).

v1 defines confluence as **price proximity** — levels that fall within the same zone_width are "confluent." But this ignores time. A Fibonacci level computed from last month's swing and a VWAP band computed from today's session landing at the same price are a *different kind* of confluence than two methods both computed from the same day's data.

```
TEMPORAL BINDING DIMENSIONS

Dimension 1: Price Proximity (v1 already has this)
  Levels within zone_width cluster together.

Dimension 2: Temporal Origin Diversity (NEW)
  A zone composed of levels derived from different time windows
  is stronger than one derived from the same time window.

  Example (STRONG temporal binding):
    - Monthly pivot from February's range → 6850
    - Weekly Fibonacci 61.8% from last week's swing → 6848
    - Today's VWAP +1σ → 6852
    - Social trace from this morning → 6850

  Example (WEAK temporal binding):
    - Daily SMA 50 → 6850
    - Daily SMA 100 → 6852
    - Daily EMA 21 → 6849
    - Daily Bollinger mid → 6851
    (All derived from the same daily close data — correlated inputs)

Dimension 3: Temporal Simultaneity (NEW)
  Methods that converge at the same price AND at the same time
  are more significant than methods that happened to agree at
  different times.

  This is the gamma oscillation analog: when neurons fire in
  synchrony, the binding is stronger. When methods "fire"
  (produce levels) at the same price simultaneously, the
  zone has stronger binding.

SCORING ADJUSTMENT:
  temporal_binding_score = (
      temporal_origin_diversity * 1.5   # Different time windows
    + temporal_simultaneity * 1.0       # Same time convergence
  )

  zone_score_v2 = zone_score_v1 + temporal_binding_score

  This means: a zone where a monthly pivot, a weekly fib, a daily
  VWAP, and a real-time social trace all agree is scored MUCH higher
  than a zone where four daily moving averages agree. The former
  represents independent confirmation across timescales. The latter
  is essentially one signal counted four times.
```

**Why this matters:** This directly addresses the problem your buddy is solving manually — he's checking weekly, monthly, then intraday. He's intuitively doing temporal binding. The v2 engine does it computationally.

---

## Revised Architecture

### System Topology (Actor Model)

Drawing from the matrix's BEAM/Elixir actor patterns, each component is a **fault-isolated actor** with its own lifecycle. In Python, this maps to isolated async tasks or processes with supervision.

```
SUPERVISION TREE (Let It Crash architecture)

Engine Supervisor
├── Data Actor (fetches market data)
│   └── If crash → restart with cached data, alert operator
│
├── Method Supervisor
│   ├── PivotActor (standard pivots)
│   ├── CamarillaActor
│   ├── FibonacciActor
│   ├── VWAPActor
│   ├── KeltnerActor
│   ├── BollingerActor
│   ├── VolumeProfileActor
│   ├── MAClusterActor
│   ├── PriorSessionActor
│   └── ATREnvelopeActor
│   └── If any child crashes → restart THAT child only.
│       Other methods continue. Engine produces zones from
│       available methods (graceful degradation, not total failure).
│       This is the Brodmann areas principle: a lesion in one
│       area doesn't collapse the whole brain.
│
├── Clusterer Actor (groups levels into zones)
│   └── Receives levels from all healthy method actors
│
├── Scorer Actor (scores zones with current weights + regime)
│   └── Includes temporal binding calculation
│
├── Social Trace Actor (manages stigmergic trace lifecycle)
│   ├── RedditScraper
│   ├── StockTwitsScraper
│   └── TraceDecayManager (runs decay on all active traces)
│   └── If social sources fail → engine continues without social
│       enrichment. Social is additive, not required.
│
├── Regime Detector Actor
│   └── Classifies current market regime (trending/ranging/volatile)
│   └── Feeds regime state to scorer for weight modulation
│
├── Flywheel Actor (outcome logger + weight updater)
│   └── Receives zone outcomes after each session
│   └── Runs error protocol
│   └── Writes updated weights to config
│
└── Alert Actor (surfaces zones to trader)
    └── Monitors price vs. active zones
    └── Fires alerts when price approaches A/B-grade zones
```

**Why actors instead of a monolithic pipeline?**

Because the matrix nails this: fault-isolated modularity means a bad data source, a crashed scraper, or a broken method calculation doesn't take down the whole system. The engine keeps producing zones from whatever is available. This is how biological systems work — you don't stop seeing because your sense of smell goes out.

### Regime Detection (the "Autonomic Nervous System")

The regime detector is the engine's autonomic nervous system. It runs continuously in the background, classifying market state, and all other components respond to its output.

```
REGIME CLASSIFICATION

Input: Recent price action (20-session rolling window)
Output: One of four regime states

TRENDING:
  - ADX > 25
  - Price above/below all major MAs (aligned)
  - Squeeze has fired and momentum is expanding
  - → Favor: Fibonacci, MA Cluster, ATR Envelopes
  - → Suppress: Bollinger (mean reversion fails in trends)

RANGING:
  - ADX < 20
  - Price oscillating around VWAP
  - MAs are flat and intertwined
  - → Favor: VWAP Bands, Bollinger, Standard Pivots
  - → Suppress: Fibonacci (swings are too small for reliable fibs)

VOLATILE:
  - ATR > 1.5x its 20-day average
  - Large intraday ranges
  - VIX elevated
  - → Widen zone_width
  - → Favor: Prior Session Levels, Camarilla (wide stops)
  - → Suppress: MA Cluster (MAs lag badly in volatile markets)

COMPRESSED:
  - ATR < 0.7x its 20-day average
  - Bollinger Bands at minimum width (squeeze building)
  - → Tighten zone_width
  - → Favor: Bollinger, Keltner (squeeze detection)
  - → All methods weighted more equally (uncertainty is high)

REGIME TRANSITION ALERTS:
  When regime changes, the system alerts the trader:
  "Regime shift detected: RANGING → TRENDING. Method weights
   adjusted. Fibonacci and MA Cluster boosted. Bollinger dampened."
```

---

## Revised Project Structure

```
confluence-engine/
├── README.md
├── pyproject.toml
├── .env.example
│
├── config/
│   ├── methods.yaml              # Method configs (human-editable priors)
│   ├── weights.json              # LIVE weights (updated by flywheel — "files over weights")
│   ├── regimes.yaml              # Regime definitions and method biases
│   ├── homeostasis.yaml          # Setpoints, bounds, circuit breakers
│   └── symbols.yaml              # Watchlist
│
├── src/
│   ├── actors/                   # Fault-isolated actor implementations
│   │   ├── base.py               # Actor base class with crash/restart semantics
│   │   ├── supervisor.py         # Supervision tree manager
│   │   ├── data_actor.py         # Market data fetching with cache fallback
│   │   ├── method_supervisor.py  # Supervises all method actors
│   │   ├── clusterer.py          # Zone clustering with temporal binding
│   │   ├── scorer.py             # Scoring with regime-adjusted weights
│   │   ├── social_trace.py       # Stigmergic trace lifecycle manager
│   │   ├── regime_detector.py    # Autonomic regime classification
│   │   ├── flywheel.py           # Outcome logging + weight updates
│   │   └── alert.py              # Price-to-zone proximity monitoring
│   │
│   ├── methods/                  # Each method is an isolated actor
│   │   ├── base.py               # compute_levels(ohlcv) -> List[Level]
│   │   ├── standard_pivots.py
│   │   ├── camarilla_pivots.py
│   │   ├── fibonacci.py
│   │   ├── vwap_bands.py
│   │   ├── keltner.py
│   │   ├── bollinger.py
│   │   ├── volume_profile.py
│   │   ├── ma_cluster.py
│   │   ├── prior_session.py
│   │   └── atr_envelopes.py
│   │
│   ├── inference/                # Active Inference engine
│   │   ├── generative_model.py   # The "protocol" — system's beliefs about zones
│   │   ├── prediction.py         # Predict zone outcomes before session
│   │   ├── error_protocol.py     # Compute prediction error after session
│   │   └── adaptation.py         # Update beliefs (files over weights)
│   │
│   ├── homeostasis/              # Self-regulation subsystem
│   │   ├── zone_width.py         # Adaptive zone width (volatility-responsive)
│   │   ├── weight_regulator.py   # Bounded weight adjustment
│   │   ├── grade_calibrator.py   # Maintain target grade distribution
│   │   └── circuit_breakers.py   # Emergency stops and alerts
│   │
│   ├── social/                   # Stigmergic trace system
│   │   ├── scrapers/
│   │   │   ├── reddit.py
│   │   │   ├── stocktwits.py
│   │   │   └── twitter.py
│   │   ├── trace.py              # Trace data model (deposit, decay, reinforce)
│   │   ├── extractor.py          # NLP level extraction from text
│   │   └── credibility.py        # Author credibility scoring
│   │
│   ├── regime/
│   │   ├── detector.py           # ADX/ATR/MA-based regime classification
│   │   ├── transitions.py        # Regime change detection and alerting
│   │   └── method_bias.py        # Per-regime method weight adjustments
│   │
│   ├── flywheel/
│   │   ├── outcome_logger.py     # Classify zone outcomes after session
│   │   ├── weight_updater.py     # Hebbian/anti-Hebbian weight adjustment
│   │   ├── feature_store.py      # Point-in-time joins for backtesting
│   │   └── metrics.py            # Flywheel speed, interest rate tracking
│   │
│   ├── temporal/
│   │   ├── binding.py            # Temporal origin diversity scoring
│   │   ├── simultaneity.py       # Cross-timescale synchrony detection
│   │   └── freshness.py          # Zone freshness and test history
│   │
│   ├── data/
│   │   ├── fetcher.py
│   │   ├── cache.py              # DuckDB with fallback
│   │   └── schemas.py
│   │
│   ├── backtest/
│   │   ├── runner.py             # Point-in-time-correct backtesting
│   │   ├── metrics.py
│   │   └── regime_stratified.py  # Performance broken out by regime
│   │
│   └── viz/
│       ├── chart.py              # Zone overlay on price chart
│       ├── heatmap.py            # Confluence density heatmap
│       ├── regime_dashboard.py   # Current regime + method weights
│       └── flywheel_dashboard.py # Flywheel speed + method accuracy trends
│
├── notebooks/
│   ├── 01_data_exploration.ipynb
│   ├── 02_method_comparison.ipynb
│   ├── 03_temporal_binding_analysis.ipynb
│   ├── 04_regime_detection_tuning.ipynb
│   ├── 05_flywheel_simulation.ipynb
│   └── 06_social_trace_dynamics.ipynb
│
├── tests/
│   ├── test_actors/
│   ├── test_methods/
│   ├── test_homeostasis/
│   ├── test_inference/
│   ├── test_temporal_binding/
│   └── test_flywheel/
│
└── scripts/
    ├── daily_scan.py
    ├── end_of_day_outcome.py     # Run after market close to log outcomes
    ├── flywheel_report.py        # Weekly flywheel health report
    └── export_levels.py
```

---

## Revised Build Roadmap

The v1 roadmap was 10 weeks. v2 extends to ~14 weeks but the first 6 weeks are identical — **v1 IS the MVP inside v2.** The biomimetic upgrades layer on top.

### Phase A: Foundation (Weeks 1-6) — Same as v1 Sprints 1-3
Build the static engine: data pipeline, 10 methods, clustering, scoring, backtesting. This produces a working tool your buddy can validate against QuantPivots immediately.

### Phase B: The Living System (Weeks 7-10)

**Sprint 4: Regime Detection + Homeostasis**
- [ ] Implement regime detector (ADX/ATR/MA analysis)
- [ ] Build weight regulator with bounds and circuit breakers
- [ ] Adaptive zone_width based on volatility
- [ ] Grade calibrator targeting distribution curve
- [ ] **Milestone: System self-adjusts parameters when market conditions change**

**Sprint 5: Flywheel + Active Inference**
- [ ] Outcome logger (classify zones after each session)
- [ ] Error protocol (prediction error calculation)
- [ ] Weight updater (Hebbian/anti-Hebbian adjustment)
- [ ] Feature store with point-in-time joins
- [ ] weights.json live update mechanism ("files over weights")
- [ ] **Milestone: System gets measurably better each week it runs**

### Phase C: Social Intelligence (Weeks 11-14)

**Sprint 6: Stigmergic Trace System**
- [ ] Trace data model with decay and reinforcement dynamics
- [ ] Reddit + StockTwits scrapers
- [ ] NLP level extractor
- [ ] Trace → zone integration (11th "method")
- [ ] **Milestone: Social traces enriching zone scores with temporal dynamics**

**Sprint 7: Temporal Binding + Dashboard**
- [ ] Temporal origin diversity scoring
- [ ] Cross-timescale simultaneity detection
- [ ] Full dashboard: zones + regime + method weights + flywheel health
- [ ] Regime-stratified backtest report
- [ ] **Milestone: Complete biomimetic system running daily**

---

## Pattern Audit: How the Five Universal Patterns Map

For the polymathically inclined — here's how every component of the Confluence Engine instantiates one of the matrix's five universal patterns:

```
┌─────────────────────────────────────────────────────────────────────┐
│                    PATTERN → COMPONENT MAP                         │
├───────────────────────┬─────────────────────────────────────────────┤
│ 1. HIERARCHICAL       │ Multi-timeframe level computation           │
│    PREDICTION         │ Regime → method bias hierarchy              │
│                       │ Active Inference generative model           │
│                       │ Zone scoring (predict outcome before seeing)│
├───────────────────────┼─────────────────────────────────────────────┤
│ 2. SPARSE DISTRIBUTED │ 10 methods, only 3-5 matter at any zone    │
│    REPRESENTATION     │ Not all methods fire for every zone         │
│                       │ High-dimensional, noise-robust              │
│                       │ (graceful degradation if methods fail)      │
├───────────────────────┼─────────────────────────────────────────────┤
│ 3. HOMEOSTATIC        │ Adaptive zone_width (volatility-coupled)    │
│    SELF-REGULATION    │ Bounded method weight drift                 │
│                       │ Grade distribution calibration              │
│                       │ Circuit breakers on anomalous conditions    │
├───────────────────────┼─────────────────────────────────────────────┤
│ 4. FAULT-ISOLATED     │ Actor model — each method is isolated       │
│    MODULARITY         │ Social layer failure ≠ engine failure       │
│                       │ Let It Crash supervision tree               │
│                       │ Bounded contexts per method (DDD)           │
├───────────────────────┼─────────────────────────────────────────────┤
│ 5. STIGMERGIC         │ Social traces with pheromone dynamics       │
│    COORDINATION       │ Price itself as primary pheromone trail     │
│                       │ Method actors communicate via shared zones  │
│                       │ (not direct state sharing)                  │
│                       │ Market participants coordinate without      │
│                       │ central planning — the engine reads the     │
│                       │ traces they leave                           │
└───────────────────────┴─────────────────────────────────────────────┘
```

---

## The Binding Problem: Solved

The matrix asks: "I have N autonomous agents/modules. They each work well in isolation. How do they produce coherent global behavior?"

For the Confluence Engine, N = 10 methods + social traces. The answer:

**Price is the binding medium.** Methods don't communicate with each other. They each independently produce levels. The clusterer detects where they "synchronize" (produce overlapping outputs). Temporal binding adds the time dimension — synchrony in price AND time is stronger than synchrony in price alone.

This is exactly how the brain solves binding: independent cortical regions process different features (edges, color, motion) and their outputs are bound by temporal synchrony (gamma oscillations at ~40Hz). The Confluence Engine's "gamma" is the clustering step — it detects when independent methods oscillate toward the same price at the same time.

---

## Design Provocations (from the Matrix, Applied)

These are questions your buddy should think about as the system evolves:

1. **Where is intelligence still a "feature" rather than the substrate?** In v1, the intelligence was a scoring formula bolted onto a data pipeline. In v2, the intelligence IS the feedback loop — the flywheel, the regime detection, the self-regulation. The pipeline serves the learning, not the other way around.

2. **What's the "interest rate" of the learning loop?** How fast does a single session's outcomes propagate into changed weights? If it takes 20 sessions to adapt, the flywheel is too slow. If it takes 1 session, it might be overreacting to noise. The optimal rate is an empirical question the system needs to discover through its own homeostasis.

3. **Where are you doing Plan-and-Execute when you should be doing ReAct?** Computing zones before the session is Plan-and-Execute. Monitoring price in real-time against those zones is ReAct. Both are needed. But don't over-plan (compute 50 methods) when the market is telling you in real-time which zones are live.

4. **What's the "free energy" (prediction error)?** Every session, measure: how surprised was the system? High surprise = the generative model is wrong = time to adapt. Low surprise = the model is calibrated = maintain current weights. The prediction error IS the signal.

5. **If 10% of your components fail, does the system degrade gracefully or catastrophically?** With the actor model: gracefully. Kill the volume profile actor and the VWAP actor simultaneously. The engine still produces zones from the remaining 8 methods. They're slightly less informed, but the system doesn't crash. That's biological robustness.
