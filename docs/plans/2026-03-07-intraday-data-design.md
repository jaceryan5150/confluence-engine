# Sprint 3: Intraday Data Integration Design

**Date:** 2026-03-07
**Status:** Approved

## Overview

Add per-timeframe cache TTL, configurable intraday interval (5m bars via yfinance), and frontend auto-refresh to enable during-session zone updates. Unlocks VWAP Bands and Volume Profile at full granularity.

## Cache TTL

Replace the current `date.today()` freshness check with per-timeframe TTL:

| Timeframe | TTL | Rationale |
|-----------|-----|-----------|
| intraday | 5 minutes | Matches refresh cycle, new 5m bar available |
| daily | End of day | Only changes at session close |
| weekly | End of day | Weekly bar finalizes Friday |
| monthly | End of day | Monthly bar finalizes month-end |

`DuckDBCache.is_fresh(symbol, timeframe)` checks `MAX(ts)` against `now - ttl` instead of `date.today()`. TTL values read from data source config, defaulting to end-of-day when null.

## Data Source Configuration

Add `data_sources` section to `methods.yaml`:

```yaml
data_sources:
  intraday:
    interval: 5m
    lookback: 5d
    cache_ttl_minutes: 5
  daily:
    interval: 1d
    lookback: 6mo
    cache_ttl_minutes: null
  weekly:
    interval: 1wk
    lookback: 2y
    cache_ttl_minutes: null
  monthly:
    interval: 1mo
    lookback: 2y
    cache_ttl_minutes: null
```

The fetcher reads interval/lookback from this config instead of hardcoding. Future provider support (Alpaca, Polygon) adds a `provider` field — fetcher routes based on it.

5m interval with 5d lookback gives ~78 bars/day, ~390/week. Sufficient for VWAP and Volume Profile computations.

## Frontend Auto-Refresh

- Toggle (on/off) in Header with interval selector (1m, 5m, 15m, 30m)
- Default: off. When enabled, calls `/recompute/{symbol}` on the interval
- Shows last refresh time and countdown to next refresh
- Disables manual recompute button during in-flight refresh
- No new API endpoints — uses existing recompute

## Error Handling & Rate Limiting

yfinance budget: ~80 requests per 6.5-hour session at 5-minute intervals. Well within unofficial limits (~2000/day).

- On fetch failure, serve stale cache. Log warning, don't block pipeline.
- API response includes `data_age_seconds` per timeframe for frontend staleness display.
- No retry loops — wait for next auto-refresh cycle on failure.

## Testing

- Cache TTL: `is_fresh()` returns False after TTL for intraday, True within TTL, end-of-day for others
- Fetcher config: reads interval/lookback from data source config
- Stale fallback: pipeline returns zones from cache on fetch failure
- Data age: API response includes per-timeframe age
- Integration: intraday data flows through VWAP Bands and Volume Profile

## Dependencies

None new. yfinance already supports `interval="5m"`.
