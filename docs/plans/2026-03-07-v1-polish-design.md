# V1 Polish & Extensions Design

## Overview

Seven polish items to bring Confluence Engine v1 from functional MVP to production-ready quality.

## Items

### 1. Theme Toggle Button

Add UI control for existing dark/light CSS variable system.

- Sun/moon SVG button in Header component
- Toggles `data-theme` attribute on `<html>`
- Persists to `localStorage('confluence-theme')`
- No Zustand state needed — reads DOM attribute directly

### 2. Network Error Handling (API Routes)

Catch network/data errors in route handlers, return appropriate HTTP status codes.

- `ConnectionError`, `TimeoutError` → 502 Bad Gateway
- `ValueError` (bad symbol, empty data) → 400 Bad Request
- Unhandled errors → FastAPI default 500
- Return `{"detail": "message"}` error bodies

### 3. Pydantic Response Models

Replace dict literals with typed Pydantic models for API responses.

- `LevelResponse` — subset of Level fields for API output
- `ZoneResponse` — zone + score + grade + nested levels
- `ZonesApiResponse` — top-level with zones list + meta
- `MethodsApiResponse` — for /methods endpoint
- Use as `response_model` on FastAPI decorators

### 4. Live Data Test

Validate daily_scan.py works against real market data.

- `tests/test_live_data.py` with `@pytest.mark.live` marker
- Tests SPY symbol end-to-end through Pipeline
- Validates: zones returned, prices > 0, grades valid
- Excluded from default test run, invoked with `pytest -m live`
- Configure pytest marker in `pyproject.toml`

### 5. weights.json Integration

Wire existing `config/weights.json` into Pipeline → Scorer.

- Pipeline reads weights.json at init, passes to Scorer
- Scorer multiplies each level's `base_weight` by method weight before aggregation
- Graceful fallback if file missing (all weights = 1.0)

### 6. OHLCV Candlestick Chart

Display price history as candlesticks with zone overlays.

- New `GET /api/ohlcv/{symbol}` endpoint
- Returns daily OHLCV bars as JSON array
- Frontend: `CandlestickSeries` from lightweight-charts v5
- Store loads OHLCV when symbol changes
- Zone price lines overlay on candlestick chart

### 7. Mobile Responsive Layout

Make dashboard usable on tablets and phones.

- CSS media query at 900px breakpoint
- Below 900px: single column, sidebar stacks below chart
- Minimum touch target 44px on interactive elements
- Header wraps gracefully on narrow screens
