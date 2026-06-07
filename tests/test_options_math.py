import pytest

from confluence_engine.engine.options_math import (
    StructureResult,
    Leg,
    build_iron_condor,
    build_calendar,
    build_butterfly,
    compute_payoff_curve,
)


def test_build_iron_condor():
    result = build_iron_condor(
        current_price=360.0,
        range_high=378.0,
        range_low=345.0,
        atr=8.0,
        dte=30,
        annual_vol=0.35,
    )
    assert isinstance(result, StructureResult)
    assert result.structure == "iron_condor"
    assert len(result.legs) == 4
    assert result.net_credit > 0
    assert result.max_profit > 0
    assert result.max_loss > 0
    assert len(result.breakevens) == 2
    assert result.breakevens[0] < result.breakevens[1]


def test_iron_condor_strikes_respect_range():
    result = build_iron_condor(
        current_price=360.0,
        range_high=378.0,
        range_low=345.0,
        atr=8.0,
        dte=30,
        annual_vol=0.35,
    )
    short_put = next(l for l in result.legs if l.type == "short_put")
    short_call = next(l for l in result.legs if l.type == "short_call")
    assert short_put.strike >= 340
    assert short_call.strike <= 385


def test_build_calendar():
    result = build_calendar(
        current_price=362.0,
        gravity_center=362.0,
        atr=8.0,
        dte_near=14,
        dte_far=45,
        annual_vol=0.35,
    )
    assert result.structure == "calendar"
    assert len(result.legs) == 2
    assert result.net_debit > 0


def test_build_butterfly():
    result = build_butterfly(
        current_price=362.0,
        gravity_center=362.0,
        atr=8.0,
        dte=30,
        annual_vol=0.35,
    )
    assert result.structure == "butterfly"
    assert len(result.legs) == 4


def test_payoff_curve_shape():
    result = build_iron_condor(
        current_price=360.0,
        range_high=378.0,
        range_low=345.0,
        atr=8.0,
        dte=30,
        annual_vol=0.35,
    )
    curve = compute_payoff_curve(result)
    assert len(curve) >= 20
    prices = [p for p, _ in curve]
    payoffs = [pnl for _, pnl in curve]
    mid_idx = len(curve) // 2
    assert payoffs[mid_idx] > payoffs[0]
    assert payoffs[mid_idx] > payoffs[-1]


def test_annual_vol_from_ohlcv():
    import numpy as np
    import pandas as pd
    from confluence_engine.engine.options_math import estimate_annual_vol

    closes = pd.Series(100.0 + np.random.uniform(-2, 2, 30))
    vol = estimate_annual_vol(closes)
    assert 0 < vol < 2.0
