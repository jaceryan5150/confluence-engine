# Range Mode + Live Tuning + Learning Architecture

**Date:** 2026-03-29
**Status:** Approved
**Author:** jryan + Claude

## Summary

The Confluence Engine expands from a single-mode S/R zone analyzer into a two-mode interactive trading workstation. Confluence mode finds where price reacts (directional plays). Range mode finds where price does nothing (income plays — iron condors, calendars, butterflies). A live tuning panel lets the trader adjust any parameter in real-time. All personal data — trade journal, notes, interaction history — stays exclusively on the trader's machine. A future local LLM learns the trader's strategy from their own data without any information leaving their hardware.

**Core thesis:** The foundational knowledge (methods, scoring, data infrastructure) is open. The edge (personal strategy, learned preferences, trade outcomes) belongs to the user. The server computes. It never remembers.

---

## Architecture Overview

### Two Modes, One Data Pipeline

Confluence and Range are two lenses on the same data. Switching modes does not re-fetch price data. Both modes use the same OHLCV cache, the same method computations, the same regime detection.

- **Confluence Mode** (exists): "Where do multiple methods agree on S/R?" — for directional trades
- **Range Mode** (new): "How range-bound is this ticker, and what options structure fits?" — for income trades

They inform each other: if Confluence shows A-grade resistance at $380 and Range mode shows the range ceiling at $378, that's two independent signals agreeing on the same level. The trader gets conviction from both views.

### Two-Zone Data Architecture

```
SERVER (Railway / your infra)          HIS MACHINE (browser + future local process)
├── OHLCV price cache (DuckDB)         ├── interaction_log (IndexedDB → DuckDB)
├── Methods + scoring logic            ├── notebooks (IndexedDB → DuckDB)
├── Range analysis engine              ├── trade_snapshots (IndexedDB → DuckDB)
├── Options structure math             ├── learned_preferences (Phase C)
├── Synthetics (MAG10)                 └── Local LLM (Phase C)
├── Base config (weights, regimes)
└── Stateless API (no user state)
```

The server is a pure computation engine. No session state. No user identity. No persistence of who asked what. Personal data — notes, trades, interaction history, P&L — never touches the server. The privacy boundary is architectural, not policy.

### Three Layers of Control

1. **Base Config (developer-controlled):** YAML files in git — methods.yaml, regime.yaml, weights.json. The engine's default brain.
2. **Live Overrides (trader-controlled):** Sliders and inputs in the dashboard. Per-session. Sent as query parameters with each API request. Don't modify base config.
3. **Notebook (trader's thoughts):** Free-form notes auto-tagged with context (symbol, mode, regime, active overrides, timestamp).

---

## Range Mode — What It Computes

### Range Score (0-100)

Five metrics combined into a single score indicating how suitable a ticker is for income trades:

| Metric | What It Measures | Computation |
|--------|-----------------|-------------|
| Range % | Width of the price channel | `(max_high - min_low) / avg_close * 100` over lookback period |
| Bollinger Width | Volatility compression/expansion | `(upper_band - lower_band) / middle_band` |
| ATR % | Normalized daily movement | `ATR(14) / close * 100` |
| Mean Reversion Score | Does price snap back to center? | Frequency of crossing back through VWAP/SMA after touching range edges |
| Days in Range | How established the channel is | Consecutive days price stays within the detected range |

Lower Range %, lower ATR %, higher Mean Reversion, and more Days in Range all increase the score.

### Range Boundaries

- **Range High:** Highest price within lookback period, validated against Confluence resistance zones
- **Range Low:** Lowest price within lookback period, validated against Confluence support zones
- **Gravity Center:** VWAP or Volume Profile POC — the price the ticker keeps returning to

Displayed on the chart as a shaded band with the gravity center marked.

### Structure Suggestion

Based on the range analysis, the engine suggests one of three structures:

| Structure | When Suggested | Criteria |
|-----------|---------------|----------|
| Iron Condor | Price near midpoint, strong range | Range Score > 60, price within 30% of gravity center |
| Calendar Spread | Price stuck at one level | Price within 1 ATR of gravity center, high mean reversion |
| Iron Butterfly | Extremely tight range | Range Score > 85, Bollinger Width below 0.03, ATR % below 1.5 |

### Strike Placement Logic

1. Short strikes placed just inside the range edges (or at Confluence-validated S/R if available)
2. Long strikes (wings) placed 1 ATR outside the range edges
3. DTE defaults to lookback period (configurable via slider)

### P&L Diagram

Payoff curve computed using Black-Scholes with implied volatility estimated from historical price data (ATR-based approximation).

**Important limitation:** Premiums are estimates, not live market quotes. Clearly labeled in the UI: "Estimated premium — verify with your broker before executing." Real options data comes with IB integration in Phase 3.

---

## Live Tuning Panel

### Confluence Mode Controls

| Control | Type | Range | Default |
|---------|------|-------|---------|
| Method weight (per method) | Slider | 0.0 — 2.0 | From weights.json |
| Method enabled | Toggle | on/off | From methods.yaml |
| Min methods for chart display | Stepper | 1 — 6 | 3 |

### Range Mode Controls

| Control | Type | Range | Default |
|---------|------|-------|---------|
| Lookback period (days) | Slider | 14 — 120 | 30 |
| DTE | Slider | 7 — 90 | 30 |
| Wing width (ATR multiplier) | Slider | 0.5 — 3.0 | 1.0 |
| Structure type | Selector | iron_condor / calendar / butterfly | auto-suggested |
| Short strike offset | Slider | 0 — 2 ATR inside range | 0.25 ATR |

### Override Behavior

- Overrides are per-session, stored in browser localStorage
- Active overrides displayed as a yellow badge: "3 overrides active"
- One-click "Reset to defaults" always visible
- Overrides sent as JSON with each API request
- Server merges overrides with base config for computation, then forgets

---

## Feedback & Journal System (Local-Only)

### Storage: IndexedDB (Phase 1-2) → Local DuckDB (Phase 3)

All personal data stored in the browser via IndexedDB. No server persistence. Migrates to local DuckDB when Phase 3 introduces the local LLM process.

### Tables

**interaction_log** — silent background capture of every meaningful action:
- timestamp, symbol, mode, action, key, old_value, new_value, regime, context_json (full override snapshot)

**notebooks** — free-form notes with auto-tagged context:
- timestamp, symbol, mode, regime, content, overrides_json

**trade_snapshots** — saved trade ideas with outcome tracking:
- timestamp, symbol, mode, regime, range_score, structure, strikes_json, dte, max_profit, max_loss, breakevens, overrides_json, outcome (null initially), outcome_notes

### CSV/Excel Import

Parser for ToS trade execution exports. Trader drops file (or configures a watched folder). Engine maps columns to trade_snapshots schema. Populates historical trades with real fills and P&L. Serves as both cold-start bootstrap data and backtest validation.

### Data Export

One-click JSON export of all local data. Non-negotiable — ships in Phase 2. Protects against browser data loss.

---

## API Design

### Server Endpoints (Stateless Computation)

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/api/zones/{symbol}?overrides={...}` | Confluence zones (existing, now with override support) |
| POST | `/api/recompute/{symbol}` | Force-refresh data + recompute (existing) |
| GET | `/api/range/{symbol}?lookback=30&overrides={...}` | Range analysis — score, boundaries, suggestion |
| GET | `/api/range/{symbol}/structure?type=iron_condor&dte=30&overrides={...}` | Options structure with strikes and P&L curve |
| GET | `/api/methods` | List active methods + weights (existing) |
| GET | `/api/symbols` | List available tickers (existing) |
| GET | `/api/ohlcv/{symbol}` | Raw candlestick data (existing) |

No logging endpoints. No notebook endpoints. No snapshot endpoints. The server computes and forgets.

### Override Flow

```
Slider move → localStorage update → next API call includes overrides
                                  → IndexedDB logs the change (local only)
```

---

## UI Layout

```
┌──────────────────────────────────────────────────────────────┐
│ CONFLUENCE ENGINE   [Confluence] [Range]   ES=F NQ=F TSLA .. │
│ ⚠ Not trading advice — estimated data, verify before trading │
├────────────────────────────────┬─────────────────────────────┤
│                                │ TUNING PANEL            [⚙] │
│   Chart                        │  (mode-specific controls)   │
│   - Confluence: candles + S/R  │                             │
│   - Range: candles + shaded    │  [3 overrides] [Reset]      │
│     band + gravity center      │                             │
│                                │ ─────────────────────────── │
│                                │ NOTEBOOK                    │
│                                │  (notes, auto-tagged)       │
│                                │  > type a note...           │
├────────────────────────────────┤                             │
│ Confluence: Zone Table         │                             │
│ Range: P&L Diagram +           │                             │
│        Structure Details       │ [Save Trade] [Export Data]  │
└────────────────────────────────┴─────────────────────────────┘
```

---

## Risk Disclaimers (UI Requirements)

1. Persistent banner: "Not trading advice — estimated data, verify with your broker before executing"
2. Any dollar amount from P&L computation labeled: "Est." prefix
3. Override badge always visible when overrides are active
4. Export button always visible — data loss prevention

---

## Known Limitations

| Limitation | Severity | Resolution |
|------------|----------|------------|
| Options premiums are estimated from historical vol, not live market | Medium | IB integration in Phase 3 provides real options data |
| Local LLM cold start — no patterns to learn from initially | Low-medium | Bootstrap with public trading research + CSV import of historical trades |
| IndexedDB can be wiped by browser clear | Medium | Export button ships day one; local DuckDB in Phase 3 |
| Single-threaded API blocks on long requests | Low (one user) | Async refactor or DB swap when scaling |
| No backtesting engine | High (credibility) | Trade journal with outcomes IS the backtest, built over time |

---

## Implementation Phases

### Phase 1: Range Analyzer + Live Tuning

- Range mode tab with score computation and chart overlay
- Structure suggestion with strike placement
- P&L diagram (estimated premiums)
- Live tuning panel with sliders for both modes
- Override indicator badge + reset button
- Risk disclaimer banner
- IndexedDB for override persistence
- **Estimated effort:** 2-3 sessions

### Phase 2: Journal Layer

- Notebook sidebar with auto-tagged notes
- Trade snapshot save/retrieve/outcome tracking
- Interaction logging (silent, local)
- CSV/Excel import from ToS trade history
- Watched folder cron for auto-import
- JSON data export button
- **Estimated effort:** 2-3 sessions

### Phase 3: Learning Layer

- Local DuckDB process (replaces IndexedDB)
- Local LLM (Ollama / llama.cpp) with bootstrap personality
- LLM reads interaction logs, notebooks, trade outcomes
- Pre-fills overrides based on pattern matching
- Confidence indicators on suggestions
- IB Gateway integration (real options data, market internals)
- **Estimated effort:** 4-6 sessions

### Build Sequence

Phase 1 gives him the tool. Phase 2 captures his usage. Phase 3 closes the learning loop. Each phase delivers standalone value. Each phase feeds the next.

---

## Product Philosophy

> "The engine is open. The intelligence is yours. We never see your trades, your P&L, or your strategy. Your learning model runs on your hardware. Your edge stays your edge."

The foundational knowledge — methods, scoring, data infrastructure — is open and shared. What the trader does with it — their adjustments, their patterns, their outcomes — belongs exclusively to them. The server computes. The trader owns. The learning stays local.
