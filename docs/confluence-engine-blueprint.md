# Confluence Engine: Multi-Method Level Aggregation System

## Architecture Blueprint v0.1

---

## Overview

A two-phase system that identifies high-probability price levels by detecting convergence across multiple independent technical methodologies, then enriches those zones with aggregated social/sentiment signal data.

**Phase 1** — Deterministic Confluence Engine (calculated, backtestable)
**Phase 2** — Social Signal Aggregation Layer (scraped, ML-enriched)

---

## Phase 1: The Confluence Engine

### Core Concept

Compute price levels from 10+ independent methodologies across multiple timeframes. Cluster nearby levels into "zones." Score each zone by convergence density, method diversity, and timeframe weight. Surface the top-scored zones as high-probability support/resistance.

### Data Sources & APIs

| Source | Cost | Data Type | Best For | Python Package |
|--------|------|-----------|----------|----------------|
| **yfinance** | Free | Daily/Weekly/Monthly OHLCV | Historical backtesting, daily levels | `yfinance` |
| **Alpaca** | Free (paper), Free (live w/ account) | Real-time + 1min bars, execution | Intraday data + live trading | `alpaca-trade-api` |
| **Polygon.io** | Free (5 API calls/min), $29/mo (starter) | Tick-level, aggregates, snapshots | High-res intraday, volume profile | `polygon` |
| **Tiingo** | Free (500 req/hr) | EOD + IEX real-time | Reliable daily data | `requests` |
| **CBOE/Yahoo** | Free | Options chains, VIX | GEX calculations (advanced) | `yfinance` |

**Recommendation:** Start with `yfinance` for daily/weekly/monthly. Add Alpaca for intraday when ready for real-time. Polygon later if you need tick-level volume profile.

### Level Calculation Methods (The "10 Lenses")

Each method independently produces a set of price levels. The engine computes all of them, then finds where they agree.

```
METHOD                      INPUTS NEEDED         LEVELS PRODUCED
─────────────────────────────────────────────────────────────────
1. Standard Pivots          Prior H/L/C           PP, R1-R3, S1-S3
2. Camarilla Pivots         Prior H/L/C           H1-H4, L1-L4
3. Fibonacci Retracements   Swing H/L             23.6%, 38.2%, 50%, 61.8%, 78.6%
4. VWAP + Std Dev Bands     Intraday price+vol    VWAP, ±1σ, ±2σ, ±3σ
5. Keltner Channels         Close, ATR            Upper/Mid/Lower bands
6. Bollinger Bands          Close                 Upper/Mid/Lower bands
7. Volume Profile (HVN/LVN) Price + Volume        High Volume Nodes, Low Volume Nodes
8. Moving Average Cluster   Close                 SMA 20/50/100/200, EMA 8/21
9. Prior Session Levels     Prior sessions        PDH, PDL, PDC, PWH, PWL, PMH, PML
10. ATR Envelopes           Close, ATR            Close ± 1x/2x/3x ATR
```

### Zone Clustering Algorithm

Individual levels from different methods will rarely land on the exact same price. The engine needs to cluster "close enough" levels into zones.

```
APPROACH: Density-Based Clustering

1. Collect all levels into a flat list with metadata:
   [(price, method, timeframe, weight), ...]

2. Sort by price

3. Sliding window clustering:
   - Define zone_width = f(ATR) — adaptive to volatility
     e.g., zone_width = ATR(14) * 0.15 for daily
   - Walk through sorted levels
   - If next level is within zone_width of current cluster center,
     add to cluster
   - Otherwise, start new cluster

4. For each cluster/zone, compute:
   - center_price: volume-weighted center of member levels
   - method_count: number of unique methods contributing
   - method_diversity: penalize if all from same "family"
     (e.g., 3 moving averages = less diverse than
      1 MA + 1 pivot + 1 fib)
   - timeframe_score: weighted sum where monthly > weekly > daily > intraday
   - freshness: has price tested this zone recently? Untested = stronger
   - departure_strength: how aggressively did price leave this zone last time?
```

### Zone Scoring Formula

```
zone_score = (
    method_count * 1.0                    # More methods = stronger
  + method_diversity_bonus * 1.5          # Diverse methods = much stronger
  + timeframe_weight * 2.0               # Higher TF = highest weight
  + freshness_score * 0.5                # Untested zones get a small boost
  + departure_strength * 0.3             # Strong prior reactions = boost
)

CLASSIFICATION:
  score >= 8.0  →  "A-grade" zone (high confluence, trade with confidence)
  score >= 5.0  →  "B-grade" zone (moderate confluence, needs confirmation)
  score <  5.0  →  "C-grade" zone (weak, monitor only)
```

### Tech Stack — Phase 1

```
LANGUAGE:       Python 3.11+
DATA:           pandas, numpy
COMPUTATION:    scipy (clustering), ta-lib or pandas-ta (indicators)
STORAGE:        DuckDB (local, fast analytical queries, you already know it)
BACKTESTING:    vectorbt or custom pandas-based engine
VISUALIZATION:  plotly (interactive charts w/ zone overlays)
API LAYER:      FastAPI (if serving to a frontend)
FRONTEND:       React + lightweight charting (TradingView widget or lightweight-charts)
```

### Project Structure

```
confluence-engine/
├── README.md
├── pyproject.toml
├── .env.example                    # API keys
│
├── config/
│   ├── methods.yaml                # Enable/disable/weight each method
│   ├── timeframes.yaml             # Timeframe hierarchy and weights
│   └── symbols.yaml                # Watchlist
│
├── src/
│   ├── data/
│   │   ├── __init__.py
│   │   ├── fetcher.py              # Unified data fetcher (yfinance/alpaca/polygon)
│   │   ├── cache.py                # DuckDB cache layer
│   │   └── schemas.py              # Data models (pydantic)
│   │
│   ├── methods/                    # Each method is a standalone module
│   │   ├── __init__.py
│   │   ├── base.py                 # Abstract base: compute_levels(ohlcv) -> List[Level]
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
│   ├── engine/
│   │   ├── __init__.py
│   │   ├── aggregator.py           # Collects levels from all methods
│   │   ├── clusterer.py            # Groups nearby levels into zones
│   │   ├── scorer.py               # Scores zones by confluence
│   │   └── zone.py                 # Zone data model
│   │
│   ├── backtest/
│   │   ├── __init__.py
│   │   ├── runner.py               # Run scored zones against historical data
│   │   ├── metrics.py              # Win rate, R-multiple, Sharpe at each grade
│   │   └── report.py               # Generate backtest reports
│   │
│   └── viz/
│       ├── __init__.py
│       ├── chart.py                # Plotly chart with zone overlays
│       └── heatmap.py              # Price vs. zone density heatmap
│
├── notebooks/
│   ├── 01_data_exploration.ipynb
│   ├── 02_method_comparison.ipynb
│   ├── 03_clustering_tuning.ipynb
│   └── 04_backtest_analysis.ipynb
│
├── tests/
│   ├── test_methods/               # Each method has unit tests
│   ├── test_clusterer.py
│   └── test_scorer.py
│
└── scripts/
    ├── daily_scan.py               # CLI: compute today's zones for watchlist
    └── export_levels.py            # Export zones to CSV/JSON for TOS import
```

### Configuration Example (methods.yaml)

```yaml
methods:
  standard_pivots:
    enabled: true
    weight: 1.0
    timeframes: [daily, weekly, monthly]

  camarilla_pivots:
    enabled: true
    weight: 1.2          # Slightly higher — maps to QuantPivots-style levels
    timeframes: [daily, weekly]

  fibonacci:
    enabled: true
    weight: 1.0
    lookback_swings: 3   # Use last 3 swing points
    levels: [0.236, 0.382, 0.5, 0.618, 0.786]
    timeframes: [daily, weekly]

  vwap_bands:
    enabled: true
    weight: 1.3           # High weight — institutional standard
    std_devs: [1, 2, 3]
    timeframes: [intraday]

  keltner:
    enabled: true
    weight: 0.8
    ema_period: 21
    atr_period: 14
    atr_multiplier: 1.5
    timeframes: [daily]

  bollinger:
    enabled: true
    weight: 0.8
    period: 20
    std_dev: 2
    timeframes: [daily]

  volume_profile:
    enabled: true
    weight: 1.5           # High weight — represents actual traded interest
    lookback_days: 20
    num_bins: 50
    timeframes: [daily]

  ma_cluster:
    enabled: true
    weight: 0.7           # Lower — these tend to cluster with each other
    periods_sma: [20, 50, 100, 200]
    periods_ema: [8, 21]
    diversity_family: "ma" # Used to penalize when scoring diversity
    timeframes: [daily]

  prior_session:
    enabled: true
    weight: 1.0
    sessions: [prior_day, prior_week, prior_month]
    timeframes: [daily]

  atr_envelopes:
    enabled: true
    weight: 0.6
    atr_period: 14
    multipliers: [1, 2, 3]
    timeframes: [daily]
```

### Key Methods — Implementation Notes

**Camarilla Pivots (likely closest to QuantPivots):**
```
H4 = Close + (High - Low) * 1.1/2
H3 = Close + (High - Low) * 1.1/4
H2 = Close + (High - Low) * 1.1/6
H1 = Close + (High - Low) * 1.1/12
L1 = Close - (High - Low) * 1.1/12
L2 = Close - (High - Low) * 1.1/6
L3 = Close - (High - Low) * 1.1/4
L4 = Close - (High - Low) * 1.1/2

Note: The H1/L1 naming in your buddy's chart screenshot matches
Camarilla convention. QuantPivots may use modified coefficients.
```

**Volume Profile (requires intraday data):**
```
1. Aggregate price+volume into N bins across the session range
2. High Volume Nodes (HVN) = bins with volume > 1 std dev above mean
3. Low Volume Nodes (LVN) = bins with volume < 1 std dev below mean
4. Point of Control (POC) = single bin with highest volume
5. Value Area = range containing 70% of volume (VA High / VA Low)
```

**Swing Detection (for Fibonacci):**
```
A swing high at index i if:
  high[i] > max(high[i-n:i]) AND high[i] > max(high[i+1:i+n+1])

A swing low at index i if:
  low[i] < min(low[i-n:i]) AND low[i] < min(low[i+1:i+n+1])

Where n = lookback/lookforward window (typically 5-10 bars)
```

---

## Phase 2: Social Signal Aggregation

### Data Sources

| Source | Method | Data Available | Difficulty |
|--------|--------|---------------|------------|
| **TradingView Ideas** | Web scrape (no official API) | Published chart ideas with price targets | Medium |
| **Twitter/X** | API v2 ($100/mo basic) | Cashtag mentions, trader callouts | Medium |
| **Reddit** (r/wallstreetbets, r/options, r/daytrading) | PRAW (free) | Sentiment, mentioned levels | Easy |
| **StockTwits** | API (free tier) | Sentiment, mentioned tickers | Easy |
| **Discord** | Bot (free) | Trading community callouts | Easy (if in servers) |
| **Finviz** | Scrape | Analyst targets, technical screener | Easy |
| **Unusual Whales / Flow** | API ($) | Options flow, strike clustering | Medium |

### NLP Pipeline for Level Extraction

Most social data is unstructured text. You need to extract *price levels* from natural language.

```
INPUT:  "Watching 6850 on ES, if it breaks could see 6800.
         Weekly support at 6780."

EXTRACTION:
  - Level: 6850, instrument: ES, direction: resistance, confidence: high
  - Level: 6800, instrument: ES, direction: support, confidence: medium
  - Level: 6780, instrument: ES, direction: support, confidence: high,
    timeframe: weekly

APPROACH:
  1. Named Entity Recognition for tickers/instruments
  2. Regex + heuristics for price level extraction
  3. Contextual classification (support vs resistance,
     timeframe mentions, conviction language)
  4. Author credibility scoring (follower count, historical accuracy)
```

### Social Zone Integration

```
For each price level extracted from social data:
  1. Map to nearest calculated zone (from Phase 1)
  2. If within zone_width → reinforce that zone's score
  3. If no nearby zone → create a "social-only" zone (lower base score)

social_boost = (
    mention_count * 0.1          # More mentions = more eyes on it
  + author_credibility * 0.3     # Verified/high-accuracy authors
  + recency * 0.2                # Last 24hrs > last week
  + platform_diversity * 0.2     # Same level on Twitter AND Reddit = stronger
)

final_zone_score = phase1_score + (social_boost * social_weight)
```

### ML Opportunities (Future)

Once you have enough labeled data (zones + outcomes), you can train models for:

- **Zone outcome prediction**: Given a zone's features (score, method mix, social signal), predict probability of a reversal vs. breakout
- **Optimal entry timing**: When price reaches a zone, predict the best entry window
- **Method weighting**: Let the model learn which methods are most predictive in current regime (trending vs. ranging)
- **Social signal quality**: Classify which social sources/authors produce actionable levels vs. noise

---

## Build Roadmap

### Sprint 1 (Week 1-2): Data + Core Methods
- [ ] Set up project structure, DuckDB, yfinance fetcher
- [ ] Implement 4 core methods: Standard Pivots, Camarilla, Prior Session, MA Cluster
- [ ] Basic visualization: plot levels on a candlestick chart
- [ ] **Milestone: Show your buddy levels on a chart and compare to QuantPivots**

### Sprint 2 (Week 3-4): Full Engine
- [ ] Implement remaining methods: Fibonacci, VWAP, Keltner, Bollinger, ATR Envelopes
- [ ] Build clusterer and scorer
- [ ] Zone heatmap visualization
- [ ] Config-driven enable/disable/weight tuning
- [ ] **Milestone: A-grade/B-grade/C-grade zone output for any symbol**

### Sprint 3 (Week 5-6): Backtesting
- [ ] Historical zone computation (rolling window)
- [ ] Price reaction analysis at each zone grade
- [ ] Win rate, average R-multiple, grade-stratified performance
- [ ] **Milestone: Statistical evidence that high-scored zones outperform**

### Sprint 4 (Week 7-8): Social Layer MVP
- [ ] Reddit scraper (PRAW) for r/daytrading, r/options
- [ ] StockTwits API integration
- [ ] Basic NLP level extraction (regex + heuristics)
- [ ] Social boost integration into zone scoring
- [ ] **Milestone: Zones enriched with social signal data**

### Sprint 5 (Week 9-10): Frontend + Real-time
- [ ] React dashboard with TradingView lightweight-charts
- [ ] Zone overlay on live chart
- [ ] Alert system (zone approached by price)
- [ ] Alpaca integration for intraday data
- [ ] **Milestone: Your buddy uses it for a live trading session**

---

## Quick Start Commands

```bash
# Create project
mkdir confluence-engine && cd confluence-engine
python -m venv .venv && source .venv/bin/activate

# Core dependencies
pip install yfinance pandas numpy scipy pandas-ta duckdb plotly pydantic pyyaml

# Social layer (Phase 2)
pip install praw tweepy requests-html spacy

# Backtesting
pip install vectorbt

# API/Frontend
pip install fastapi uvicorn
```

---

## Key Design Decisions

**Why DuckDB over SQLite?**
Analytical queries (aggregations, window functions) are 10-100x faster. You're doing a lot of "compute X across all symbols and timeframes" — DuckDB is built for that. You already have MotherDuck connected if you want cloud sync later.

**Why config-driven methods?**
Your buddy needs to experiment — turn methods on/off, adjust weights, see how the zones change. YAML config means he can tweak without touching code. This is exactly what you described: "turn certain metrics on or off, weight things higher or lower."

**Why start with Camarilla?**
The H1/L1 labels in your buddy's TOS screenshot match Camarilla pivot naming convention. This is the most likely candidate for QuantPivots' core algorithm, possibly with modified coefficients. Start here for the fastest path to "matching" his current indicator.

**Why not ML from the start?**
You need labeled data first. Phase 1 generates the features (zone characteristics). Live trading generates the labels (did price reverse or break through?). Once you have 3-6 months of labeled zone data, *then* ML becomes powerful.

---

## Validation Strategy (Proving It Works)

### Step 1: Compare to QuantPivots
- Run Camarilla pivots on same symbols/timeframes your buddy uses
- Compare output levels to his QuantPivot levels
- If within 5-10 ticks, you've likely identified the core formula

### Step 2: Confluence vs. Single-Method
- Backtest zones scored >= 8 (A-grade) vs. random single-method levels
- Hypothesis: A-grade zones should show higher reversal rate

### Step 3: Social Enrichment Value
- Compare zone performance with vs. without social boost
- Hypothesis: socially-validated zones should show stronger reactions

### Step 4: Live Paper Trading
- Run the engine daily, generate zones before market open
- Your buddy paper trades only A-grade zones for 2-4 weeks
- Compare to his QuantPivots-based results over same period
