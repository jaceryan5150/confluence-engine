# V1 Polish Implementation Plan

## Task 1: Pydantic Response Models
**Files:** `src/confluence_engine/models.py`, `src/confluence_engine/api/routes.py`
1. Add `LevelResponse`, `ZoneResponse`, `ZonesApiResponse`, `MethodsApiResponse` to models.py
2. Refactor routes.py to use response models instead of dict literals
3. Add `response_model` to FastAPI decorators
4. Run tests: `uv run pytest tests/test_api.py -v`

## Task 2: Network Error Handling
**Files:** `src/confluence_engine/api/routes.py`
1. Add try/except around pipeline calls in get_zones and recompute
2. Catch ConnectionError/TimeoutError → HTTPException(502)
3. Catch ValueError → HTTPException(400)
4. Add test cases for error handling
5. Run tests: `uv run pytest tests/test_api.py -v`

## Task 3: weights.json Integration
**Files:** `src/confluence_engine/engine/pipeline.py`, `src/confluence_engine/engine/scorer.py`
1. Pipeline.__init__ reads config/weights.json
2. Pass method_weights dict to Scorer
3. Scorer applies weight multiplier to base_weight in scoring
4. Add tests for weighted scoring
5. Run tests: `uv run pytest tests/test_scorer.py tests/test_pipeline.py -v`

## Task 4: Live Data Test
**Files:** `tests/test_live_data.py`, `pyproject.toml`
1. Register `live` pytest marker in pyproject.toml
2. Create test_live_data.py with @pytest.mark.live
3. Test Pipeline end-to-end with SPY symbol
4. Validate zones structure and reasonable values
5. Verify: `uv run pytest -m "not live" -v` (skips live), `uv run pytest -m live -v` (runs live)

## Task 5: OHLCV API Endpoint
**Files:** `src/confluence_engine/api/routes.py`, `src/confluence_engine/models.py`
1. Add OHLCVBar response model
2. Add GET /ohlcv/{symbol} endpoint that fetches daily data
3. Add test for OHLCV endpoint
4. Run tests: `uv run pytest tests/test_api.py -v`

## Task 6: Theme Toggle Button
**Files:** `frontend/src/components/Header.tsx`
1. Add theme toggle button with sun/moon SVGs
2. Toggle data-theme attribute and localStorage
3. Verify: `cd frontend && npm run build`

## Task 7: Mobile Responsive Layout + OHLCV Chart
**Files:** `frontend/src/App.tsx`, `frontend/src/components/ZoneChart.tsx`, `frontend/src/store.ts`, `frontend/src/services/api.ts`, `frontend/src/types.ts`
1. Add OHLCV types to types.ts
2. Add fetchOHLCV to api.ts
3. Add ohlcv state and loadOHLCV action to store.ts
4. Update ZoneChart to render CandlestickSeries with zone overlays
5. Add responsive CSS to App.tsx (media query at 900px)
6. Verify: `cd frontend && npm run build`
