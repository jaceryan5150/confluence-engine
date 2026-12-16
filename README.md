# Confluence Engine

A personal futures-trading tool. It computes support/resistance levels from ten
independent technical-analysis methods, clusters the ones that land near each
other into price zones, and scores every zone by how many *unrelated* methods
agree on it.

The idea is old and simple. Any single method — floor-trader pivots, Fibonacci
retracements, a stack of moving averages — scatters lines all over a chart, and
most of them are noise. What's actually interesting is *agreement*. When a
standard pivot, the 61.8% Fibonacci level, and last week's high all land within a
couple of points of each other, that cluster is more likely to matter than any
one line on its own. Confluence Engine makes that agreement measurable instead of
something you eyeball.

I built it for my own trading, and as a worked example for a friend who wanted to
learn to build his own tooling rather than lean on a paid black-box indicator.
It's open-core on purpose: the whole point is that you can read exactly how every
number on the screen was produced.

**It is not trading advice, and it does not predict anything.** It scores where
methods agree — that is the entire claim. The options figures are *estimates*
derived from historical volatility, not live option prices. Read
[Honest limits](#honest-limits) before you act on anything it shows you.

---

## How it works

```
         ┌──────────────────────────────────────────────────┐
         │              10 technical methods                 │
         │                                                  │
         │  Standard Pivots    Bollinger Bands   Fibonacci  │
         │  Camarilla Pivots   Keltner Channels  MA Cluster │
         │  Prior Session H/L  ATR Envelopes     Vol Profile│
         │  VWAP Bands                                      │
         └──────────────┬───────────────────────────────────┘
                        │ each emits price levels, per timeframe
                        ▼
              ┌───────────────────┐
              │     Clusterer     │  groups nearby levels into zones;
              │  (ATR-adaptive)   │  band width scales with volatility
              └────────┬──────────┘
                       ▼
              ┌───────────────────┐
              │      Scorer       │  method agreement, family diversity,
              │                   │  timeframe weight, proximity to price
              └────────┬──────────┘
                       ▼
              ┌───────────────────┐
              │     A / B / C     │  graded by score — by default the
              │   graded zones    │  top band is A, the next is B
              └───────────────────┘
```

Each method runs across its configured timeframes (monthly, weekly, daily,
intraday) and returns a list of price levels. The clusterer sorts all levels by
price and walks them, keeping a running weighted center and pulling in any level
within the current band width. That band width is not fixed — it's derived from
daily ATR, so a zone is "a few points wide" in quiet markets and wider when
things are moving.

Each resulting zone gets a score from four factors:

- **Method agreement** — how many methods landed in the zone, each contributing
  its configured weight.
- **Family diversity** — three *different families* agreeing (a pivot, a volume
  method, an envelope) counts for more than three variations on the same idea.
  The ten methods fall into six families: pivot, session, volume, envelope,
  moving-average, and Fibonacci.
- **Timeframe weight** — a monthly level outranks a daily one, which outranks an
  intraday one.
- **Proximity** — despite the name, a small bonus that *grows with distance* from
  the current price, saturating about 1% out: a zone ~1% or more away gets it, a
  zone sitting right at price gets almost nothing. (As written, the factor is
  inverted relative to its name.)

Scores become **A / B / C** grades. By default grading is percentile-based (the
top ~15% of zones by score are A, up to ~50% are B), with absolute score floors
so a thin, low-confluence tape can't inflate a handful of weak zones into A's. If
there are too few zones to rank meaningfully, it falls back to fixed score
thresholds. All of these cutoffs live in config, not in code.

### Regime awareness

Before scoring, the engine classifies the current daily regime as **trending,
ranging, volatile, or compressed** — from ADX(14), the current ATR relative to
its own 20-period average, and whether the 9/21/50 moving averages are stacked in
order. The regime then re-weights the methods through a config table: Fibonacci
and MA cluster get a boost in trends, VWAP and Bollinger in ranges, and so on.
Effective weights are clamped to a sane band so no single multiplier can run
away.

To be clear about what this is: it's **deterministic rules reading a config
file**, not a learned model. There's no training loop and nothing adaptive in the
machine-learning sense — just thresholds I picked and can defend, all editable in
`config/regime.yaml`.

---

## Two views

The dashboard has two modes that share the same data and cache:

**Confluence** — a candlestick chart with only the A-grade zones backed by three
or more methods drawn on as overlay price lines, colored by direction (green
support, red resistance, gold for mixed) rather than by grade; a sortable zone
table where you can expand any zone to see exactly which methods and levels built
it, and where the grade itself shows as a color (gold A, gray B/C); the active
method weights, the detected regime, a symbol selector, and auto-refresh on a
1m / 5m / 15m / 30m timer with per-timeframe data-age badges so you always know
how stale the cache is.

**Range / options** — for the premium-selling side of things. It scores each
symbol for how *range-bound* it currently is (a 0–100 composite over range width,
Bollinger width, ATR%, mean-reversion frequency, and how long price has held the
range), then suggests and prices an options structure — iron condor, calendar, or
butterfly — with legs, breakevens, a payoff curve, net credit/debit, and
Black-Scholes delta/theta. If earnings fall inside the window, it flags them,
because selling premium into an earnings print is its own kind of risk.

A tuning sidebar is always open: per-method weight sliders in confluence mode,
and lookback / DTE / wing-width / strike-offset sliders plus a structure picker in
range mode. Your tweaks are saved in the browser (IndexedDB) so they survive a
refresh.

---

## Run it

**Prerequisites:** Python 3.12+, Node.js 20.19+ / 22.12+, [uv](https://docs.astral.sh/uv/)

```bash
# Clone and install
git clone https://github.com/jaceryan5150/confluence-engine.git && cd confluence-engine
uv sync --dev
cp .env.example .env

# Warm the data cache — fetches OHLCV for every symbol/timeframe.
# This is the one slow step (it's hitting the data providers), so let it finish.
uv run python scripts/warm_cache.py

# Start the API
uv run uvicorn confluence_engine.api.app:create_app --factory --port 8000

# In a second terminal — start the dashboard
cd frontend && npm install && npm run dev
```

Open **http://localhost:5173** for the dashboard, or **http://localhost:8000/docs**
for the FastAPI interactive API docs.

No API keys are required — it runs on free `yfinance` data out of the box. Keys
only buy you better intraday data (see [Data](#data)).

### CLI scanner

```bash
uv run python scripts/daily_scan.py
```

Prints color-coded confluence zones for every configured symbol straight to the
terminal — handy for a quick morning look without the dashboard.

---

## Methods

| Method | Family | What it computes |
|--------|--------|-----------------|
| Standard Pivots | pivot | Floor-trader PP, R1–R3, S1–S3 |
| Camarilla | pivot | Camarilla H1–H4, L1–L4 from the prior bar |
| Prior Session | session | Prior day / week / month high, low, close |
| VWAP Bands | volume | VWAP with 1/2/3 standard-deviation bands |
| Volume Profile | volume | POC, Value Area High / Low from the volume distribution |
| Bollinger Bands | envelope | 20-period SMA with 2σ bands |
| Keltner Channels | envelope | 20-period EMA with ATR-based bands |
| ATR Envelopes | envelope | Close ± 1×/2× ATR |
| MA Cluster | moving_average | SMA at 9, 21, 50, 100, 200 |
| Fibonacci | fibonacci | 5-level retracement off the swing high/low |

Each method is a small, self-contained plugin that implements one `Method`
Protocol (`compute_levels`) and registers itself by name. Adding an eleventh
takes three edits, not two: a new file, a config block, and an import line in
`methods/registry.py` — registration fires off hardcoded per-module imports in
`_load()`, so there's no true auto-discovery.

---

## Configuration

Everything that defines behavior lives in `config/`, editable without touching
code:

- **`symbols.yaml`** — the watchlist. The defaults are a mix of index and
  commodity futures (ES, NQ, CL, GC), a couple of large-cap stocks, and one
  synthetic composite. Add or remove symbols freely.
- **`methods.yaml`** — which methods are on, each one's base weight, family, and
  timeframes, plus the per-timeframe data-source intervals and cache TTLs.
- **`weights.json`** — method weights the scorer loads at runtime. These are
  hand-tuned defaults. (There's a `_meta` block with a `sessions_trained`
  counter — that's a placeholder for a future tuning loop that isn't built, so
  don't read it as "trained.")
- **`regime.yaml`** — regime detection thresholds, the per-regime weight
  multipliers, adaptive zone-width scaling, and the grade cutoffs.
- **`synthetics.yaml`** — definitions for synthetic composite tickers, built as a
  weighted blend of real tickers' OHLCV so you can track a custom basket as if it
  were one symbol.

---

## Data

OHLCV comes from a multi-provider fetcher with a deliberate priority order:
**Polygon.io → Alpaca → yfinance**. yfinance is always there as the free
fallback, so the thing runs with zero keys; Polygon or Alpaca keys (set in
`.env`) only improve intraday quality. Futures stay on yfinance regardless,
because clean continuous-contract intraday data isn't on the free tiers — a real
limitation, stated so you're not surprised by it.

Everything is cached write-through in a local **DuckDB** file. Intraday data has a
short TTL; daily and above refresh once a day. And the fetcher degrades honestly:
if a live fetch fails, it logs it and serves the last good cached bars rather than
blanking the screen — so when the network is down, you're looking at *stale* data,
and the age badge tells you so.

---

## Honest limits

The things this tool does **not** do are as important as the things it does:

- **It scores agreement, not outcomes.** A high-confluence zone is a place many
  methods agree, nothing more. There is no backtest, no hit-rate, and no
  validation in this repo that these zones actually hold. Treat the grades as a
  structured opinion, not evidence.
- **The options prices are estimates.** Premiums and Greeks come from
  Black-Scholes fed with *historical* volatility as a stand-in for implied vol.
  They are not live quotes and will drift from a real chain. The UI carries a
  banner saying exactly this, and so does the pricing module. Verify against your
  broker before you place anything.
- **Nothing here is adaptive or "AI".** It's deterministic technical analysis
  plus rule-based regime weighting. No model, no learning.
- **It's a personal project**, built around how I trade and what I wanted to show
  a friend. It is not a product, not supported, and not trading advice.

---

## API

All routes are under `/api`. The frontend is just a client of these.

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/zones/{symbol}` | GET | Scored confluence zones (uses cache) |
| `/api/recompute/{symbol}` | POST | Force a fresh fetch and recompute |
| `/api/methods` | GET | Active methods and their weights |
| `/api/symbols` | GET | Configured watchlist |
| `/api/ohlcv/{symbol}` | GET | Daily bars for charting |
| `/api/range/{symbol}` | GET | Range-quality analysis for one symbol |
| `/api/range/summary` | GET | Range analysis across the whole watchlist |
| `/api/range/{symbol}/structure` | GET | Build and price an options structure |

---

## Project layout

```
src/confluence_engine/
  models.py          Pydantic models (Level, Zone, ScoredZone, regime config)
  methods/           10 TA methods as Protocol-based plugins + registry
  engine/            Pipeline: fetch → compute → cluster → score, plus
                     regime detection, weight modulation, range + options math
  data/              DuckDB write-through cache + multi-provider fetcher
  api/               FastAPI app and routes
config/              symbols, methods, weights, regime, synthetics
frontend/            React + Vite + TypeScript dashboard
scripts/
  warm_cache.py      Pre-fetch all symbols so the dashboard loads fast
  daily_scan.py      Terminal zone scanner
```

Roughly 3,200 lines of Python and 2,200 of TypeScript.

---

## Development

```bash
uv run pytest                    # full test suite
uv run pytest -m "not live"      # skip tests that hit real market data
uv run ruff check src/           # lint
uv run ruff format src/          # format
```

There are just over 150 tests (152 test functions across 27 files as of this
writing) covering the methods, the clusterer, the scorer and grade calibration,
regime detection and modulation, the options math, the cache/TTL logic, and the
API. A few are marked `live` and reach out to real market data; `-m "not live"`
runs everything else offline.

---

## Deploy

There's a multi-stage `Dockerfile` that builds the frontend, installs the Python
side, and serves the built dashboard straight from the API container (the FastAPI
app mounts the static build in production). `railway.toml` wires it up for Railway
with a health check on `/api/methods`, but the container runs anywhere.

```bash
docker build -t confluence-engine .
docker run -p 8000:8000 confluence-engine
```

---

## Tech stack

- **Backend:** Python 3.12, FastAPI, Pydantic v2, DuckDB, pandas, pandas-ta,
  numpy/scipy; data via yfinance, Alpaca, and Polygon.
- **Frontend:** React 19, Vite, TypeScript, Tailwind CSS v4, lightweight-charts,
  Zustand.
- **Tooling:** uv (Python), npm (frontend), ruff, pytest.

---

## License

See [`LICENSE`](LICENSE) for the terms. One honest caveat: the `LICENSE` file and
the license field in `pyproject.toml` currently disagree, so treat `LICENSE` as
the authoritative one — reconciling the two is on my list.
