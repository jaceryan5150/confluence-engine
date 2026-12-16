# Confluence Engine — Trader's Guide

**For Matt** | Built by Jordan + Claude | March 2026

---

## What This Is

The Confluence Engine is a two-mode trading workstation that answers two questions:

1. **"Where will price react?"** → Confluence Mode (directional plays)
2. **"What's going nowhere?"** → Range Mode (income plays — iron condors, calendars, butterflies)

It runs 10 independent technical methods against any ticker, clusters their outputs, and scores where they agree. The more methods that independently point at the same price, the stronger the signal. That's confluence.

**What it's NOT:** A black box. Every number you see has a method behind it, a weight you can change, and a score you can trace. The engine computes. You decide. Your edge stays yours.

---

## The Philosophy

### Open Engine, Private Edge

The foundational knowledge — the methods, the scoring math, the data infrastructure — is open. Anyone can see how Standard Pivots are calculated or what weight VWAP carries.

What YOU do with it is yours. Your adjustments, your patterns, your trade outcomes — that data never leaves your machine. When we build the learning layer, the AI that learns your strategy runs on YOUR hardware. We never see your P&L. We never see your edge.

Why? Because the moment we see your signal, we introduce bias. The engine needs to stay neutral. It computes the same math for everyone. What makes it valuable for YOU is what you do after — which sliders you move, which structures you pick, which trades work. That's your intellectual property.

### Not Trading Advice

Everything in this tool is estimated from historical data. The premiums, the Greeks, the probabilities — they're all computed from price history, not live options market quotes. They will differ from what you see in ToS. Always verify with your broker before executing.

The tool tells you where the math converges. It doesn't tell you to trade.

---

## Two Modes

### Confluence Mode — "Where Will Price React?"

This is the S/R finder. It runs 10 methods across 4 timeframes, clusters their outputs, and scores the zones where multiple methods agree.

**What you see on the chart:**
- Green lines = **Support** zones (methods agree price should bounce here)
- Red lines = **Resistance** zones (methods agree price should stall here)
- Thick solid = 4+ methods converging (highest conviction)
- Thin dashed = 3 methods converging (still significant)
- Only A-grade zones with 3+ methods show on the chart (noise filtered)

**What you see in the sidebar:**
- Every zone listed with grade, price, method count, score
- Click to expand and see which specific methods contributed

**When to use it:** Directional trades. You want to know where to enter long, where to take profit, where to set stops. The A-grade zones with 5-6 methods are the levels the market "knows about" from multiple independent angles.

### Range Mode — "What's Going Nowhere?"

This is the income trade analyzer. It computes how range-bound a ticker is and suggests options structures.

**What you see:**
- Range Score (0-100) — higher = better income candidate
- Range boundaries (red ceiling, green floor, blue gravity center)
- Suggested structure (iron condor / calendar / butterfly)
- P&L diagram with estimated strikes, premiums, and payoff curve
- Risk/Reward ratio and Probability of Profit
- Estimated Greeks (delta and theta)
- Earnings warning (if earnings fall within your DTE)

**What you see in the watchlist:**
- All 7 symbols ranked by Range Score at a glance
- Click any row to drill into that ticker's range analysis

**When to use it:** You have a ticker you think is sideways. Drop it in, check the Range Score. If it's 70+, the math agrees with your gut. The engine suggests strikes based on the range boundaries and shows you the estimated P&L before you go to ToS to execute.

---

## The 10 Methods

Each method computes price levels independently. They don't talk to each other. The engine clusters their outputs after the fact — that's what makes confluence meaningful. If Fibonacci and VWAP and Standard Pivots all independently point at $362, none of them "knew" about the others. That's three separate mathematical reasons to pay attention to $362.

| Method | What It Computes | Levels | Weight | Why It Matters |
|--------|-----------------|--------|--------|---------------|
| **Standard Pivots** | Classic floor pivots (PP, S1-S3, R1-R3) from prior period H/L/C | 7 per timeframe | 1.0 | Institutional reference — market makers and algos use these |
| **Camarilla** | Tighter pivot variant (S1-S4, R1-R4) with focus on mean reversion zones | 8 per timeframe | 1.2 | Better for intraday range plays, tighter levels than standard |
| **Prior Session** | Yesterday's high, low, close. Prior week's. Prior month's. | 9 levels | 1.0 | Pure price memory — the market remembers these levels |
| **VWAP Bands** | Volume-weighted average price ± 1σ, 2σ, 3σ from intraday data | 7 levels | 1.3 | Where institutional money actually transacted — highest weight for a reason |
| **Volume Profile** | Point of Control (most-traded price), Value Area High/Low | 3 levels | 1.3 | POC is the price the market agreed on most — gravity center |
| **Bollinger Bands** | 20-period SMA ± 2 standard deviations | 3 levels | 1.0 | Volatility envelope — price tends to mean-revert within the bands |
| **Keltner Channels** | 20 EMA ± 1.5 × ATR | 3 levels | 1.0 | ATR-based envelope — less sensitive to price spikes than Bollinger |
| **ATR Envelopes** | Close ± 1 ATR, ± 2 ATR | 5 levels | 0.9 | Expected daily range boundaries — "price probably stays inside this" |
| **MA Cluster** | SMA at 9, 21, 50, 100, 200 periods | 5 levels | 0.8 | Where moving averages stack = dynamic S/R. Lowest weight because lagging |
| **Fibonacci** | 23.6%, 38.2%, 50%, 61.8%, 78.6% retracements from swing H/L | 5 levels | 1.1 | Swing-based retracements — traders watch these reflexively |

### Why the Weights Are What They Are

**VWAP and Volume Profile (1.3):** These are the only methods that incorporate actual volume — where money changed hands, not just where price went. A pivot level with no volume behind it is math. A VWAP level with heavy volume is a battlefield.

**Camarilla (1.2) and Fibonacci (1.1):** Slightly elevated because they produce tighter, more actionable levels. Camarilla is favored by intraday mean-reversion traders. Fibonacci is watched by swing traders globally.

**Standard Pivots, Prior Session, Bollinger, Keltner (1.0):** Baseline. Solid, well-established, but less volume-aware.

**ATR Envelopes (0.9):** Slightly discounted because ATR envelopes are wide and non-specific — they define a range, not a level.

**MA Cluster (0.8):** Lowest weight because moving averages are lagging indicators. By the time a 200 SMA matters, everyone already sees it. Still useful when multiple MAs converge at one price.

### What You Can Change

Every weight is adjustable in real-time via the Tuning Panel sliders. If you think VWAP matters more than 1.3, slide it to 1.8. If you think Fibonacci is overrated, slide it to 0.5. The zones recompute instantly.

**What changing weights does:** It makes levels from that method count more (or less) toward the zone's total score. A zone with VWAP at 1.8 weight and Fibonacci at 0.5 weight will score very differently than the defaults.

**When to change them:** When your experience tells you a method is more or less reliable in the current market. Trending market? Maybe boost Fibonacci and MA Cluster, reduce Bollinger. Choppy range? Boost VWAP and Camarilla, reduce Fibonacci.

---

## Method Families

Methods are grouped into families. When the engine scores a zone, it rewards **diversity** — a zone with methods from different families scores higher than a zone with methods from the same family.

| Family | Methods | What It Represents |
|--------|---------|-------------------|
| **pivot** | Standard Pivots, Camarilla | Calculated reference levels from prior periods |
| **session** | Prior Session | Raw price memory (yesterday's high/low/close) |
| **volume** | VWAP Bands, Volume Profile | Where money actually changed hands |
| **envelope** | Bollinger, Keltner, ATR Envelopes | Volatility boundaries |
| **moving_average** | MA Cluster | Trend-following averages |
| **fibonacci** | Fibonacci | Swing retracements |

**Why diversity matters:** A zone with Pivots + VWAP + Fibonacci (3 different families) is a stronger signal than Pivots + Camarilla + Standard Pivots (all pivot family). The first zone has three independent mathematical reasons to exist. The second has one reason computed three ways.

---

## Timeframes

Each method runs across multiple timeframes. Higher timeframes carry more weight because those levels are watched by more participants with more capital.

| Timeframe | Data | Weight Multiplier | Who Watches It |
|-----------|------|:-----------------:|---------------|
| **Monthly** | 2-year lookback | **3.0×** | Funds, institutions, long-term swing traders |
| **Weekly** | 2-year lookback | **2.0×** | Swing traders, position traders |
| **Daily** | 6-month lookback | **1.0×** | Day traders, the primary trading frame |
| **Intraday** | 5-day, 5-min bars (Polygon) | **0.5×** | Scalpers, intraday mean-reversion |

**What this means:** A monthly pivot at $6500 contributes 3× more to a zone's score than a daily pivot at $6500. If both a monthly and daily pivot land at the same price, that zone is very strong — it's a level that matters on both the macro and micro scale.

---

## How Scoring Works

Every zone gets scored on four components:

```
Score = Method Count (weighted)
      + Diversity Bonus (× 1.5)
      + Timeframe Weight (× 2.0)
      + Proximity Bonus (× 0.5)
```

| Component | What It Rewards | Example |
|-----------|----------------|---------|
| **Method Count** | More methods = more confidence | 5 methods at their respective weights |
| **Diversity** | Different families = independent confirmation | 3 families out of 3 methods = 1.0 diversity |
| **Timeframe** | Higher timeframe = stronger level | Monthly level → 3.0 × 2.0 = 6.0 added to score |
| **Proximity** | Levels near current price matter more right now | Small bonus for nearby zones |

### Grades

| Grade | Threshold | Meaning | Chart Visibility |
|-------|:---------:|---------|-----------------|
| **A** | ≥ 8.0 | High-conviction — multiple methods, diverse families, strong timeframes | Shown (3+ methods only) |
| **B** | ≥ 5.0 | Moderate — fewer methods or same family | Hidden on chart, visible in sidebar |
| **C** | < 5.0 | Weak — single method or low weight | Hidden everywhere |

Grades are also calibrated by percentile — in any given computation, the top 15% of zones by score get A, the next 35% get B, the rest get C. This prevents grade inflation when there are many zones.

---

## Regime Detection

The engine detects the current market regime and adjusts method weights automatically:

| Regime | What It Means | Methods Boosted | Methods Reduced |
|--------|--------------|-----------------|-----------------|
| **Trending** | ADX > 25, MAs aligned | Fibonacci (1.4×), MA Cluster (1.4×) | Bollinger (0.7×), Camarilla (0.7×) |
| **Ranging** | ADX < 20, price oscillating | VWAP (1.4×), Bollinger (1.4×), Camarilla (1.3×) | Fibonacci (0.7×), MA Cluster (0.7×) |
| **Volatile** | ATR spiking above normal | Prior Session (1.3×), Camarilla (1.3×), ATR Envelopes (1.3×) | MA Cluster (0.6×) |
| **Compressed** | ATR below normal, squeeze forming | Bollinger (1.4×), Keltner (1.4×) | (none reduced) |

The regime badge in the header tells you which mode is active. The method weight modulation happens automatically — you don't need to change anything. But you CAN override it with the tuning sliders if you disagree.

---

## Range Mode — The Scoring

When you switch to Range Mode, the engine computes five metrics to determine if a ticker is a good income candidate:

| Metric | What It Answers | How It Scores |
|--------|----------------|---------------|
| **Range %** | How wide is the channel? | Tighter = better. 5% range scores 10/20, 10% scores 0/20 |
| **Bollinger Width** | Is volatility compressing? | Tighter bands = better. Squeeze conditions score highest |
| **ATR %** | How much does it move per day? | Lower = better. 1% daily ATR is calm, 4% is wild |
| **Mean Reversion** | When it hits the walls, does it bounce back? | Higher = better. 1.0 means it always snaps back to center |
| **Days in Range** | How long has the range held? | More days = better. 30 days in range = established pattern |

Each metric scores 0-20. Total Range Score is 0-100. Higher = better condor/calendar candidate.

### Structure Suggestions

| Structure | When Suggested | What It Means |
|-----------|---------------|---------------|
| **Iron Condor** | Range Score > 60, price near middle | "Sell both sides. Bet it stays in the box." |
| **Calendar Spread** | Price stuck at gravity center, high reversion | "Sell time decay at the center price." |
| **Iron Butterfly** | Range Score > 85, very tight range | "Max premium, tightest range bet." |

### Strike Placement

The engine places strikes based on the range boundaries:

1. **Short strikes** → just inside the range edges (offset by 0.25 ATR default)
2. **Long strikes (wings)** → 1 ATR outside the range edges
3. **DTE** → defaults to match your lookback period

If Confluence Mode shows A-grade support at $345 and Range Mode shows the range floor at $347, the engine places the short put near that validated level. Two independent signals agreeing on the same strike — that's the magic of the two modes talking to each other.

### What You See on Each Structure

| Field | What It Means |
|-------|--------------|
| **Est. Max Profit** | Most you make if price stays in range (per contract = 100 shares) |
| **Est. Max Loss** | Most you lose if price blows past your wings (per contract) |
| **R:R** | Risk/Reward ratio. 1:0.88 means you risk $0.88 for every $1 of potential profit |
| **Est. PoP** | Probability of Profit — estimated chance the trade is profitable at expiration |
| **Delta** | Directional exposure. Near 0 = market neutral (what you want for income) |
| **Theta** | Daily time decay. Positive = you collect money every day (what you want) |
| **Breakevens** | Prices where you go from profit to loss |
| **Earnings Warning** | Orange banner if earnings fall within your DTE — high risk to sell premium |

**All dollar amounts are estimates.** They come from Black-Scholes with historical volatility, not live option quotes. Your broker will show the real bid/ask. Use these for structure evaluation, not exact fills.

---

## What You Can Change (Tuning Panel)

### Confluence Mode
| Slider | What It Does | Range |
|--------|-------------|-------|
| Method weights (each) | How much that method's levels count toward zone scores | 0.0 — 2.0 |
| Method toggle | Enable/disable individual methods | On/Off |

### Range Mode
| Slider | What It Does | Range | Default |
|--------|-------------|-------|---------|
| **Lookback** | How many days of history to analyze | 14 — 120 | Auto-linked to DTE |
| **DTE** | Days to expiration for the options structure | 7 — 90 | 30 |
| **Wing Width** | How far outside the range to place protective strikes (in ATR units) | 0.5 — 3.0 | 1.0 |
| **Strike Offset** | How far inside the range to place short strikes (in ATR units) | 0 — 2.0 | 0.25 |
| **Structure** | Force a specific structure type or let the engine pick | Auto / IC / Cal / Fly | Auto |

### Override Rules
- A yellow badge shows when you have active overrides: "3 overrides"
- One-click "Reset" returns everything to defaults
- Overrides persist across browser sessions (saved in your browser, not on the server)
- The engine never permanently changes from your overrides — they're your session, your preferences

---

## Data Sources

| Source | What It Feeds | Quality |
|--------|-------------|---------|
| **Polygon.io** | Stock intraday (5-min bars for TSLA, NVDA, etc.) | Good — real market data |
| **Alpaca** | Stock intraday (1-min fallback) | Good — backup if Polygon rate-limited |
| **yfinance** | Daily, weekly, monthly, futures intraday (1h) | Adequate — free, sometimes delayed |

Futures (ES=F, NQ=F, CL=F, GC=F) use yfinance for all timeframes. Stocks get 5-minute intraday from Polygon.

---

## The Symbols

| Symbol | Name | Has Intraday |
|--------|------|:------------:|
| ES=F | E-mini S&P 500 | Yes (1h) |
| NQ=F | E-mini Nasdaq 100 | Yes (1h) |
| TSLA | Tesla | Yes (5-min) |
| NVDA | Nvidia | Yes (5-min) |
| MAG10 | Your Mag-10 Composite | Daily only |
| CL=F | Crude Oil | Yes (1h) |
| GC=F | Gold | Yes (1h) |

### MAG10 — Your Custom Index

Your weighted composite of 10 mega-caps:

| Stock | Divisor | Weight |
|-------|---------|--------|
| AAPL | /2.7 | 15% |
| NVDA | /1.8 | 15% |
| GOOGL | /3.0 | 14% |
| MSFT | /5.0 | 14% |
| AMZN | /2.2 | 10% |
| TSLA | /4.5 | 10% |
| AVGO | /3.5 | 7% |
| META | /6.5 | 7% |
| JPM | /3.2 | 5% |
| PLTR | /1.8 | 5% |

The engine fetches all 10 stocks, applies the formula `(price / divisor) × weight`, sums them into a synthetic OHLCV series, and runs the full 10-method pipeline on it. You can adjust the weights and divisors in `config/synthetics.yaml`.

---

## What's Coming Next

| Phase | What | Timeline |
|-------|------|----------|
| **Phase 2: Journal** | Notebook for notes, trade snapshot save/review, outcome tracking, CSV import from ToS | Next |
| **Phase 3: Learning** | Local AI on your machine that learns your patterns and pre-fills your preferences | After enough journal data |
| **IB Integration** | Real options data, live Greeks, market internals (ADD, TICK, PCALL) | Phase 3 |

---

## Quick Reference — What the Chart Lines Mean

### Confluence Mode
| Line | Meaning |
|------|---------|
| Green solid (thick) | Strong support — 4+ methods agree |
| Green dashed | Support — 3 methods agree |
| Red solid (thick) | Strong resistance — 4+ methods agree |
| Red dashed | Resistance — 3 methods agree |
| Label: `S 5` | Support zone, 5 methods converging |
| Label: `R 4` | Resistance zone, 4 methods converging |

### Range Mode
| Line | Meaning |
|------|---------|
| Red dashed | Range ceiling (highest price in lookback) |
| Green dashed | Range floor (lowest price in lookback) |
| Blue solid | Gravity center (price it keeps returning to) |

### Both Modes
| Element | Meaning |
|---------|---------|
| Green volume bars | Up candle volume |
| Red volume bars | Down candle volume |
| Yellow badge "3 overrides" | You've adjusted 3 parameters from defaults |
| Orange earnings banner | Earnings within your DTE — careful with premium selling |

---

## URLs

- **Live app:** https://confluence-engine-production-309b.up.railway.app
- **API docs (Swagger):** https://confluence-engine-production-309b.up.railway.app/docs

---

**Questions? Feedback? Things that feel wrong?** Write them down — in the app when the notebook ships, or text Jordan. Every piece of feedback makes this better. The engine is built to learn from how you use it. Your instincts are the signal.
