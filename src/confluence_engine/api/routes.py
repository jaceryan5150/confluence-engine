from __future__ import annotations

import json as json_module
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request

from confluence_engine.engine.options_math import (
    build_butterfly,
    build_calendar,
    build_iron_condor,
    estimate_annual_vol,
)
from confluence_engine.engine.pipeline import PipelineResult
from confluence_engine.engine.range_analyzer import analyze_range, get_next_earnings
from confluence_engine.models import (
    DataAgeResponse,
    LegResponse,
    MetaResponse,
    MethodResponse,
    MethodsApiResponse,
    OHLCVBar,
    RangeResponse,
    StructureResponse,
    SymbolResponse,
    ZoneResponse,
    ZonesApiResponse,
)

logger = logging.getLogger(__name__)


def create_router() -> APIRouter:
    router = APIRouter()

    @router.get("/zones/{symbol}", response_model=ZonesApiResponse)
    def get_zones(symbol: str, request: Request) -> ZonesApiResponse:
        pipeline = request.app.state.pipeline
        try:
            result = pipeline.compute_zones_with_age(symbol)
        except (ConnectionError, TimeoutError) as e:
            logger.error("Upstream data fetch failed for %s: %s", symbol, e)
            raise HTTPException(status_code=502, detail="Upstream data source unavailable")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        return _format_response(symbol, result)

    @router.post("/recompute/{symbol}", response_model=ZonesApiResponse)
    def recompute(symbol: str, request: Request) -> ZonesApiResponse:
        pipeline = request.app.state.pipeline
        try:
            result = pipeline.recompute_with_age(symbol)
        except (ConnectionError, TimeoutError) as e:
            logger.error("Upstream data fetch failed for %s: %s", symbol, e)
            raise HTTPException(status_code=502, detail="Upstream data source unavailable")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        return _format_response(symbol, result)

    @router.get("/methods", response_model=MethodsApiResponse)
    def get_methods(request: Request) -> MethodsApiResponse:
        pipeline = request.app.state.pipeline
        return MethodsApiResponse(
            methods=[
                MethodResponse(
                    name=m.name,
                    family=m.family,
                    weight=m.base_weight,
                    effective_weight=None,
                )
                for m in pipeline.registry.get_enabled_methods()
            ]
        )

    @router.get("/symbols", response_model=list[SymbolResponse])
    def get_symbols(request: Request) -> list[SymbolResponse]:
        symbols = request.app.state.symbols
        return [SymbolResponse(symbol=s["symbol"], name=s["name"]) for s in symbols]

    @router.get("/ohlcv/{symbol}", response_model=list[OHLCVBar])
    def get_ohlcv(symbol: str, request: Request) -> list[OHLCVBar]:
        pipeline = request.app.state.pipeline
        try:
            ohlcv = pipeline.fetcher.fetch(symbol, ["daily"])
        except (ConnectionError, TimeoutError) as e:
            logger.error("Upstream data fetch failed for %s: %s", symbol, e)
            raise HTTPException(status_code=502, detail="Upstream data source unavailable")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        df = ohlcv.get("daily")
        if df is None or df.empty:
            return []

        bars = []
        for _, row in df.iterrows():
            bars.append(OHLCVBar(
                time=str(row.name.date()) if hasattr(row.name, 'date') else str(row.name),
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                volume=float(row.get("volume", 0)),
            ))
        return bars

    @router.get("/range/summary")
    def get_range_summary(request: Request, lookback: int = 30) -> list[dict]:
        """Return range analysis for all configured symbols."""
        pipeline = request.app.state.pipeline
        symbols = request.app.state.symbols
        results = []
        for sym_info in symbols:
            symbol = sym_info["symbol"]
            try:
                ohlcv = pipeline.fetch_ohlcv(symbol)
                daily = ohlcv.get("daily")
                if daily is None or daily.empty:
                    continue
                analysis = analyze_range(daily, lookback=lookback)
                current_price = float(daily["close"].iloc[-1])
                results.append({
                    "symbol": symbol,
                    "name": sym_info.get("name", symbol),
                    "current_price": round(current_price, 2),
                    "range_score": analysis.range_score,
                    "range_pct": analysis.range_pct,
                    "suggested_structure": analysis.suggested_structure,
                    "days_in_range": analysis.days_in_range,
                })
            except Exception:
                continue
        results.sort(key=lambda x: x["range_score"], reverse=True)
        return results

    @router.get("/range/{symbol}", response_model=RangeResponse)
    def get_range(symbol: str, request: Request, lookback: int = 30) -> RangeResponse:
        pipeline = request.app.state.pipeline
        try:
            ohlcv = pipeline.fetch_ohlcv(symbol)
        except (ConnectionError, TimeoutError) as e:
            logger.error("Upstream data fetch failed for %s: %s", symbol, e)
            raise HTTPException(status_code=502, detail="Upstream data source unavailable")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        daily = ohlcv.get("daily")
        if daily is None or daily.empty:
            raise HTTPException(status_code=422, detail="No daily data available for symbol")
        if len(daily) < lookback:
            raise HTTPException(
                status_code=422,
                detail=f"Insufficient data: need {lookback} bars, got {len(daily)}",
            )

        analysis = analyze_range(daily, lookback=lookback)

        # Best-effort regime detection — don't fail the request if it errors
        regime_name: str | None = None
        try:
            result = pipeline.compute_zones_with_age(symbol)
            regime_name = result.regime.regime if result.regime is not None else None
        except Exception:
            pass

        # Best-effort earnings warning — don't fail the request if lookup errors
        earnings_date: str | None = None
        earnings_warning: str | None = None
        try:
            earnings_date = get_next_earnings(symbol)
            if earnings_date is not None:
                from datetime import date
                today = date.today()
                delta = (date.fromisoformat(earnings_date) - today).days
                if 0 <= delta <= lookback:
                    earnings_warning = (
                        f"Earnings on {earnings_date} — {delta} days away. "
                        "Selling premium into earnings is high risk."
                    )
        except Exception:
            pass

        return RangeResponse(
            symbol=symbol,
            range_score=float(analysis.range_score),
            range_pct=analysis.range_pct,
            bollinger_width=analysis.bollinger_width,
            atr_pct=analysis.atr_pct,
            mean_reversion=analysis.mean_reversion,
            days_in_range=analysis.days_in_range,
            range_high=analysis.range_high,
            range_low=analysis.range_low,
            gravity_center=analysis.gravity_center,
            suggested_structure=analysis.suggested_structure,
            regime=regime_name,
            next_earnings=earnings_date,
            earnings_warning=earnings_warning,
        )

    @router.get("/range/{symbol}/structure", response_model=StructureResponse)
    def get_structure(
        symbol: str,
        request: Request,
        type: str = "iron_condor",
        dte: int = 30,
        lookback: int = 30,
        wing_width_atr: float = 1.0,
        strike_offset_atr: float = 0.25,
        overrides: str | None = None,
    ) -> StructureResponse:
        valid_types = {"iron_condor", "calendar", "butterfly"}
        if type not in valid_types:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid structure type '{type}'. Must be one of: {', '.join(sorted(valid_types))}",
            )

        pipeline = request.app.state.pipeline
        try:
            ohlcv = pipeline.fetch_ohlcv(symbol)
        except (ConnectionError, TimeoutError) as e:
            logger.error("Upstream data fetch failed for %s: %s", symbol, e)
            raise HTTPException(status_code=502, detail="Upstream data source unavailable")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        daily = ohlcv.get("daily")
        if daily is None or daily.empty:
            raise HTTPException(status_code=422, detail="No daily data available for symbol")
        if len(daily) < lookback:
            raise HTTPException(
                status_code=422,
                detail=f"Insufficient data: need {lookback} bars, got {len(daily)}",
            )

        analysis = analyze_range(daily, lookback=lookback)

        # Parse optional overrides JSON
        parsed_overrides: dict = {}
        if overrides:
            try:
                parsed_overrides = json_module.loads(overrides)
            except (json_module.JSONDecodeError, ValueError) as e:
                raise HTTPException(status_code=400, detail=f"Invalid overrides JSON: {e}")

        current_price = float(daily["close"].iloc[-1])
        annual_vol = estimate_annual_vol(daily["close"])

        # ATR from mean of (high-low) over last 14 bars
        tail = daily.iloc[-14:]
        atr = float((tail["high"] - tail["low"]).mean())

        range_high = float(parsed_overrides.get("range_high", analysis.range_high))
        range_low = float(parsed_overrides.get("range_low", analysis.range_low))
        gravity_center = float(parsed_overrides.get("gravity_center", analysis.gravity_center))

        if type == "iron_condor":
            result = build_iron_condor(
                current_price=current_price,
                range_high=range_high,
                range_low=range_low,
                atr=atr,
                dte=dte,
                annual_vol=annual_vol,
                wing_width_atr=wing_width_atr,
                strike_offset_atr=strike_offset_atr,
            )
        elif type == "calendar":
            dte_near = max(dte // 2, 7)
            result = build_calendar(
                current_price=current_price,
                gravity_center=gravity_center,
                atr=atr,
                dte_near=dte_near,
                dte_far=dte,
                annual_vol=annual_vol,
            )
        else:  # butterfly
            result = build_butterfly(
                current_price=current_price,
                gravity_center=gravity_center,
                atr=atr,
                dte=dte,
                annual_vol=annual_vol,
            )

        return StructureResponse(
            structure=result.structure,
            legs=[
                LegResponse(
                    type=leg.type,
                    strike=leg.strike,
                    premium=round(leg.premium, 2),
                    dte=leg.dte,
                    delta=leg.delta,
                    theta=leg.theta,
                )
                for leg in result.legs
            ],
            dte=result.dte,
            net_credit=result.net_credit,
            net_debit=result.net_debit,
            max_profit=result.max_profit,
            max_loss=result.max_loss,
            breakevens=result.breakevens,
            payoff_curve=[[p, v] for p, v in result.payoff_curve],
            risk_reward_ratio=result.risk_reward_ratio,
            probability_of_profit=result.probability_of_profit,
            total_delta=result.total_delta,
            total_theta=result.total_theta,
        )

    return router


def _format_response(symbol: str, result: PipelineResult) -> ZonesApiResponse:
    regime_name = result.regime.regime if result.regime is not None else None

    return ZonesApiResponse(
        zones=[ZoneResponse.from_scored_zone(z) for z in result.zones],
        meta=MetaResponse(
            symbol=symbol,
            computed_at=datetime.now(timezone.utc).isoformat(),
            methods_active=len(set(
                level.method for z in result.zones for level in z.zone.levels
            )),
            zone_count=len(result.zones),
            data_age=[
                DataAgeResponse(timeframe=tf, age_seconds=age)
                for tf, age in result.data_age.items()
            ],
            regime=regime_name,
        ),
    )
