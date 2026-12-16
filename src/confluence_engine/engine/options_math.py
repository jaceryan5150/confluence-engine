"""
Options pricing and payoff curve estimation for the Confluence Engine.

IMPORTANT: All premiums produced by this module are ESTIMATES derived from
historical (realized) volatility used as a proxy for implied volatility.
They are NOT live market prices. Do not use these figures for actual trade
execution without verifying against real option chains.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


@dataclass
class Leg:
    """A single option leg in a multi-leg structure."""

    type: str  # "long_put" | "short_put" | "long_call" | "short_call"
    strike: float
    premium: float  # estimated premium per share (positive = received/paid)
    dte: int
    delta: float = 0.0  # Black-Scholes delta (positive = long call / short put exposure)
    theta: float = 0.0  # Black-Scholes theta per day (negative = time decay cost)


@dataclass
class StructureResult:
    """Complete description of an options structure with P&L analytics."""

    structure: str  # "iron_condor" | "calendar" | "butterfly"
    legs: list[Leg]
    dte: int
    net_credit: float = 0.0  # positive when structure is net credit
    net_debit: float = 0.0  # positive when structure is net debit
    max_profit: float = 0.0
    max_loss: float = 0.0
    breakevens: list[float] = field(default_factory=list)
    payoff_curve: list[tuple[float, float]] = field(default_factory=list)
    risk_reward_ratio: float = 0.0  # max_profit / max_loss (e.g. 1.13 = $1.13 per $1 risked)
    probability_of_profit: float = 0.0  # estimated probability trade is profitable at expiration
    total_delta: float = 0.0  # net delta of the full structure
    total_theta: float = 0.0  # net theta per day of the full structure


# ---------------------------------------------------------------------------
# Volatility estimation
# ---------------------------------------------------------------------------


def estimate_annual_vol(closes: pd.Series) -> float:
    """Estimate annualised volatility from a series of closing prices.

    Uses log returns x sqrt(252) -- standard realised-vol calculation.

    Args:
        closes: Series of closing prices (at least 2 observations).

    Returns:
        Annualised volatility as a decimal (e.g. 0.35 = 35%).
    """
    log_returns = np.log(closes / closes.shift(1)).dropna()
    if len(log_returns) == 0:
        return 0.0
    daily_std = float(np.std(log_returns, ddof=1))
    return daily_std * math.sqrt(252)


# ---------------------------------------------------------------------------
# Black-Scholes core
# ---------------------------------------------------------------------------


def _norm_cdf(x: float) -> float:
    """Standard normal CDF via math.erfc (no scipy dependency)."""
    return 0.5 * math.erfc(-x / math.sqrt(2))


def _estimate_pop(
    current_price: float,
    lower_be: float,
    upper_be: float,
    annual_vol: float,
    dte: int,
) -> float:
    """Estimate probability of profit for an iron condor/butterfly.

    Uses normal distribution based on historical volatility. The trade profits
    when the underlying stays between the two breakeven prices at expiration.

    Args:
        current_price: Current underlying price.
        lower_be:      Lower breakeven price.
        upper_be:      Upper breakeven price.
        annual_vol:    Annualised volatility (historical, decimal).
        dte:           Days to expiration.

    Returns:
        Estimated probability as a decimal (e.g. 0.73 = 73%).
    """
    daily_vol = annual_vol / math.sqrt(252)
    period_vol = daily_vol * math.sqrt(dte)
    if period_vol <= 0 or current_price <= 0:
        return 0.5

    z_lower = math.log(lower_be / current_price) / period_vol
    z_upper = math.log(upper_be / current_price) / period_vol

    prob_below_lower = _norm_cdf(z_lower)
    prob_above_upper = 1 - _norm_cdf(z_upper)

    return round(1 - prob_below_lower - prob_above_upper, 3)


def _black_scholes_call(
    spot: float, strike: float, t_years: float, r: float, sigma: float
) -> float:
    """Black-Scholes price for a European call.

    Args:
        spot:    Current underlying price.
        strike:  Strike price.
        t_years: Time to expiry in years.
        r:       Risk-free rate (annualised, decimal).
        sigma:   Volatility (annualised, decimal).

    Returns:
        Estimated call premium per share.
    """
    if t_years <= 0 or sigma <= 0:
        return max(spot - strike, 0.0)

    sqrt_t = math.sqrt(t_years)
    d1 = (math.log(spot / strike) + (r + 0.5 * sigma**2) * t_years) / (sigma * sqrt_t)
    d2 = d1 - sigma * sqrt_t
    return spot * _norm_cdf(d1) - strike * math.exp(-r * t_years) * _norm_cdf(d2)


def _black_scholes_put(spot: float, strike: float, t_years: float, r: float, sigma: float) -> float:
    """Black-Scholes price for a European put via put-call parity."""
    call = _black_scholes_call(spot, strike, t_years, r, sigma)
    return call - spot + strike * math.exp(-r * t_years)


# ---------------------------------------------------------------------------
# Greeks (delta, theta)
# ---------------------------------------------------------------------------


def _bs_delta_call(S: float, K: float, T: float, r: float, sigma: float) -> float:
    """Black-Scholes call delta."""
    if T <= 0 or sigma <= 0:
        return 1.0 if S > K else 0.0
    d1 = (math.log(S / K) + (r + sigma**2 / 2) * T) / (sigma * math.sqrt(T))
    return _norm_cdf(d1)


def _bs_delta_put(S: float, K: float, T: float, r: float, sigma: float) -> float:
    """Black-Scholes put delta."""
    return _bs_delta_call(S, K, T, r, sigma) - 1.0


def _bs_theta_call(S: float, K: float, T: float, r: float, sigma: float) -> float:
    """Black-Scholes call theta (per calendar day)."""
    if T <= 0 or sigma <= 0:
        return 0.0
    d1 = (math.log(S / K) + (r + sigma**2 / 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    pdf_d1 = math.exp(-(d1**2) / 2) / math.sqrt(2 * math.pi)
    theta = -S * pdf_d1 * sigma / (2 * math.sqrt(T)) - r * K * math.exp(-r * T) * _norm_cdf(d2)
    return theta / 365  # per calendar day


def _bs_theta_put(S: float, K: float, T: float, r: float, sigma: float) -> float:
    """Black-Scholes put theta (per calendar day)."""
    if T <= 0 or sigma <= 0:
        return 0.0
    d1 = (math.log(S / K) + (r + sigma**2 / 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    pdf_d1 = math.exp(-(d1**2) / 2) / math.sqrt(2 * math.pi)
    theta = -S * pdf_d1 * sigma / (2 * math.sqrt(T)) + r * K * math.exp(-r * T) * _norm_cdf(-d2)
    return theta / 365


def _leg_greeks(
    leg_type: str,
    S: float,
    K: float,
    T: float,
    r: float,
    sigma: float,
) -> tuple[float, float]:
    """Return (delta, theta) for a single leg, sign-adjusted for position direction.

    Short legs negate the Greeks so the aggregate reflects net exposure.

    Returns:
        (delta, theta) rounded to 3 and 2 decimal places respectively.
    """
    is_call = "call" in leg_type
    is_short = leg_type.startswith("short_")

    raw_delta = _bs_delta_call(S, K, T, r, sigma) if is_call else _bs_delta_put(S, K, T, r, sigma)
    raw_theta = _bs_theta_call(S, K, T, r, sigma) if is_call else _bs_theta_put(S, K, T, r, sigma)

    sign = -1.0 if is_short else 1.0
    return round(sign * raw_delta, 3), round(sign * raw_theta, 2)


# ---------------------------------------------------------------------------
# Strike rounding
# ---------------------------------------------------------------------------


def _round_strike(price: float, tick: float | None = None) -> float:
    """Round a price to the nearest standard option strike increment.

    Increments:
        < $50  -> $0.50 ticks
        $50-200 -> $1.00 ticks
        > $200  -> $5.00 ticks
    """
    if tick is None:
        if price < 50:
            tick = 0.5
        elif price <= 200:
            tick = 1.0
        else:
            tick = 5.0
    return round(price / tick) * tick


# ---------------------------------------------------------------------------
# Structure builders
# ---------------------------------------------------------------------------


def build_iron_condor(
    current_price: float,
    range_high: float,
    range_low: float,
    atr: float,
    dte: int,
    annual_vol: float,
    wing_width_atr: float = 1.0,
    strike_offset_atr: float = 0.25,
    risk_free_rate: float = 0.05,
) -> StructureResult:
    """Build an iron condor around a defined price range.

    Short strikes are placed just inside the range boundaries (offset inward by
    ``strike_offset_atr x ATR``). Long wings are placed ``wing_width_atr x ATR``
    further out for defined-risk protection.

    Args:
        current_price:     Current underlying price.
        range_high:        Upper boundary of the expected trading range.
        range_low:         Lower boundary of the expected trading range.
        atr:               Average True Range -- used for strike placement.
        dte:               Days to expiration.
        annual_vol:        Annualised volatility (historical proxy for IV).
        wing_width_atr:    Width of protective wings as a multiple of ATR.
        strike_offset_atr: How far inside the range to place the short strikes.
        risk_free_rate:    Risk-free interest rate.

    Returns:
        StructureResult with all four legs, P&L analytics, and payoff curve.
    """
    t_years = dte / 365.0
    spot = current_price

    # Short strikes: just inside range boundaries
    short_call_strike = _round_strike(range_high - strike_offset_atr * atr)
    short_put_strike = _round_strike(range_low + strike_offset_atr * atr)

    # Long (wing) strikes: further outside for protection
    long_call_strike = _round_strike(short_call_strike + wing_width_atr * atr)
    long_put_strike = _round_strike(short_put_strike - wing_width_atr * atr)

    # Premiums via Black-Scholes
    short_call_premium = _black_scholes_call(
        spot, short_call_strike, t_years, risk_free_rate, annual_vol
    )
    long_call_premium = _black_scholes_call(
        spot, long_call_strike, t_years, risk_free_rate, annual_vol
    )
    short_put_premium = _black_scholes_put(
        spot, short_put_strike, t_years, risk_free_rate, annual_vol
    )
    long_put_premium = _black_scholes_put(
        spot, long_put_strike, t_years, risk_free_rate, annual_vol
    )

    # Greeks per leg
    sc_delta, sc_theta = _leg_greeks("short_call", spot, short_call_strike, t_years, risk_free_rate, annual_vol)
    lc_delta, lc_theta = _leg_greeks("long_call", spot, long_call_strike, t_years, risk_free_rate, annual_vol)
    sp_delta, sp_theta = _leg_greeks("short_put", spot, short_put_strike, t_years, risk_free_rate, annual_vol)
    lp_delta, lp_theta = _leg_greeks("long_put", spot, long_put_strike, t_years, risk_free_rate, annual_vol)

    legs = [
        Leg(type="short_call", strike=short_call_strike, premium=short_call_premium, dte=dte, delta=sc_delta, theta=sc_theta),
        Leg(type="long_call", strike=long_call_strike, premium=long_call_premium, dte=dte, delta=lc_delta, theta=lc_theta),
        Leg(type="short_put", strike=short_put_strike, premium=short_put_premium, dte=dte, delta=sp_delta, theta=sp_theta),
        Leg(type="long_put", strike=long_put_strike, premium=long_put_premium, dte=dte, delta=lp_delta, theta=lp_theta),
    ]

    # Net credit: receive short premiums, pay long premiums
    net_credit = (short_call_premium + short_put_premium) - (long_call_premium + long_put_premium)
    net_credit = max(net_credit, 0.0)  # clamp to non-negative (estimate artefact guard)

    call_width = long_call_strike - short_call_strike
    put_width = short_put_strike - long_put_strike
    wing_width = min(call_width, put_width)

    max_profit = net_credit
    max_loss = wing_width - net_credit

    # Breakevens at expiration
    be_lower = short_put_strike - net_credit
    be_upper = short_call_strike + net_credit

    rr_ratio = round(max_profit / max_loss, 2) if max_loss > 0 else 0.0
    pop = _estimate_pop(spot, be_lower, be_upper, annual_vol, dte)

    total_delta = round(sc_delta + lc_delta + sp_delta + lp_delta, 3)
    total_theta = round(sc_theta + lc_theta + sp_theta + lp_theta, 2)

    result = StructureResult(
        structure="iron_condor",
        legs=legs,
        dte=dte,
        net_credit=round(net_credit, 2),
        net_debit=0.0,
        max_profit=round(max_profit, 2),
        max_loss=round(max_loss, 2),
        breakevens=[round(be_lower, 2), round(be_upper, 2)],
        risk_reward_ratio=rr_ratio,
        probability_of_profit=pop,
        total_delta=total_delta,
        total_theta=total_theta,
    )
    result.payoff_curve = compute_payoff_curve(result)
    return result


def build_calendar(
    current_price: float,
    gravity_center: float,
    atr: float,
    dte_near: int,
    dte_far: int,
    annual_vol: float,
    risk_free_rate: float = 0.05,
) -> StructureResult:
    """Build a calendar (time) spread at the gravity center.

    Sells the near-term option and buys the far-term option at the same strike.
    The spread profits when price remains near the strike as the near leg
    decays faster than the far leg.

    Args:
        current_price:  Current underlying price.
        gravity_center: Target strike (typically near current price).
        atr:            Average True Range (retained for API consistency).
        dte_near:       Days to expiration for the short (near) leg.
        dte_far:        Days to expiration for the long (far) leg.
        annual_vol:     Annualised volatility.
        risk_free_rate: Risk-free interest rate.

    Returns:
        StructureResult with two legs and net debit.
    """
    strike = _round_strike(gravity_center)
    t_near = dte_near / 365.0
    t_far = dte_far / 365.0
    spot = current_price

    near_premium = _black_scholes_call(spot, strike, t_near, risk_free_rate, annual_vol)
    far_premium = _black_scholes_call(spot, strike, t_far, risk_free_rate, annual_vol)

    # Greeks: use each leg's own DTE for delta/theta
    sc_delta, sc_theta = _leg_greeks("short_call", spot, strike, t_near, risk_free_rate, annual_vol)
    lc_delta, lc_theta = _leg_greeks("long_call", spot, strike, t_far, risk_free_rate, annual_vol)

    legs = [
        Leg(type="short_call", strike=strike, premium=near_premium, dte=dte_near, delta=sc_delta, theta=sc_theta),
        Leg(type="long_call", strike=strike, premium=far_premium, dte=dte_far, delta=lc_delta, theta=lc_theta),
    ]

    net_debit = far_premium - near_premium

    net_debit_clamped = round(max(net_debit, 0.0), 2)
    total_delta = round(sc_delta + lc_delta, 3)
    total_theta = round(sc_theta + lc_theta, 2)
    return StructureResult(
        structure="calendar",
        legs=legs,
        dte=dte_far,
        net_credit=0.0,
        net_debit=net_debit_clamped,
        max_profit=0.0,  # calendar max profit is theta-dependent; not computable at expiry
        max_loss=net_debit_clamped,
        breakevens=[],
        risk_reward_ratio=0.0,  # not computable for calendars without full vol surface
        probability_of_profit=0.0,  # requires term structure modeling; skipped for v1
        total_delta=total_delta,
        total_theta=total_theta,
    )


def build_butterfly(
    current_price: float,
    gravity_center: float,
    atr: float,
    dte: int,
    annual_vol: float,
    risk_free_rate: float = 0.05,
) -> StructureResult:
    """Build a long call butterfly centred on the gravity center.

    Structure: buy 1 lower call, sell 2 middle calls, buy 1 upper call.
    Wings are placed +/- 0.5 x ATR from the body strike.

    Args:
        current_price:  Current underlying price.
        gravity_center: Body strike target.
        atr:            Average True Range -- determines wing width (+/- 0.5 x ATR).
        dte:            Days to expiration.
        annual_vol:     Annualised volatility.
        risk_free_rate: Risk-free interest rate.

    Returns:
        StructureResult with four legs (two long wing calls, two short body calls).
    """
    body_strike = _round_strike(gravity_center)
    wing_offset = 0.5 * atr
    lower_strike = _round_strike(body_strike - wing_offset)
    upper_strike = _round_strike(body_strike + wing_offset)

    t_years = dte / 365.0
    spot = current_price

    lower_premium = _black_scholes_call(spot, lower_strike, t_years, risk_free_rate, annual_vol)
    body_premium = _black_scholes_call(spot, body_strike, t_years, risk_free_rate, annual_vol)
    upper_premium = _black_scholes_call(spot, upper_strike, t_years, risk_free_rate, annual_vol)

    # Greeks per leg
    ll_delta, ll_theta = _leg_greeks("long_call", spot, lower_strike, t_years, risk_free_rate, annual_vol)
    sb1_delta, sb1_theta = _leg_greeks("short_call", spot, body_strike, t_years, risk_free_rate, annual_vol)
    sb2_delta, sb2_theta = _leg_greeks("short_call", spot, body_strike, t_years, risk_free_rate, annual_vol)
    ul_delta, ul_theta = _leg_greeks("long_call", spot, upper_strike, t_years, risk_free_rate, annual_vol)

    # Long butterfly: buy lower, sell 2x body, buy upper
    legs = [
        Leg(type="long_call", strike=lower_strike, premium=lower_premium, dte=dte, delta=ll_delta, theta=ll_theta),
        Leg(type="short_call", strike=body_strike, premium=body_premium, dte=dte, delta=sb1_delta, theta=sb1_theta),
        Leg(type="short_call", strike=body_strike, premium=body_premium, dte=dte, delta=sb2_delta, theta=sb2_theta),
        Leg(type="long_call", strike=upper_strike, premium=upper_premium, dte=dte, delta=ul_delta, theta=ul_theta),
    ]

    net_debit = (lower_premium + upper_premium) - 2 * body_premium
    net_debit_clamped = round(max(net_debit, 0.0), 2)
    max_profit = round(max((body_strike - lower_strike) - net_debit, 0.0), 2)

    # Breakevens for a long call butterfly: lower wing + debit, upper wing - debit
    be_lower = lower_strike + net_debit_clamped
    be_upper = upper_strike - net_debit_clamped

    rr_ratio = round(max_profit / net_debit_clamped, 2) if net_debit_clamped > 0 else 0.0
    pop = _estimate_pop(spot, be_lower, be_upper, annual_vol, dte)

    total_delta = round(ll_delta + sb1_delta + sb2_delta + ul_delta, 3)
    total_theta = round(ll_theta + sb1_theta + sb2_theta + ul_theta, 2)

    result = StructureResult(
        structure="butterfly",
        legs=legs,
        dte=dte,
        net_credit=0.0,
        net_debit=net_debit_clamped,
        max_profit=max_profit,
        max_loss=net_debit_clamped,
        breakevens=[round(be_lower, 2), round(be_upper, 2)],
        risk_reward_ratio=rr_ratio,
        probability_of_profit=pop,
        total_delta=total_delta,
        total_theta=total_theta,
    )
    result.payoff_curve = compute_payoff_curve(result)
    return result


# ---------------------------------------------------------------------------
# Payoff curve
# ---------------------------------------------------------------------------


def compute_payoff_curve(
    result: StructureResult,
    n_points: int = 50,
) -> list[tuple[float, float]]:
    """Compute the at-expiration P&L curve for a multi-leg structure.

    The price range spans +/- 25% around the weighted mid-strike of all legs,
    providing enough width to show both profitable and loss regions.

    Args:
        result:   A StructureResult with populated legs.
        n_points: Number of price points in the curve (minimum 20).

    Returns:
        List of (price, pnl) tuples sorted by price.
    """
    if not result.legs:
        return []

    n_points = max(n_points, 20)

    strikes = [leg.strike for leg in result.legs]
    mid = sum(strikes) / len(strikes)
    price_min = mid * 0.75
    price_max = mid * 1.25

    prices = np.linspace(price_min, price_max, n_points)
    return [(float(p), _expiry_pnl(result.legs, float(p))) for p in prices]


def _expiry_pnl(legs: list[Leg], price_at_expiry: float) -> float:
    """Compute total P&L at expiration for a list of legs at a given price."""
    total = 0.0
    for leg in legs:
        intrinsic = _intrinsic_value(leg.type, leg.strike, price_at_expiry)
        if leg.type.startswith("short_"):
            # Received premium, owe intrinsic at expiry
            total += leg.premium - intrinsic
        else:
            # Paid premium, receive intrinsic at expiry
            total += intrinsic - leg.premium
    return total


def _intrinsic_value(leg_type: str, strike: float, price: float) -> float:
    """Intrinsic (expiry) value for a single option."""
    if "call" in leg_type:
        return max(price - strike, 0.0)
    elif "put" in leg_type:
        return max(strike - price, 0.0)
    return 0.0
