"""Shared test helpers for constructing model objects."""

from confluence_engine.models import Level, Zone


def make_level(price: float, method: str = "test", label: str = "L1",
               tf: str = "daily", base_weight: float = 1.0) -> Level:
    return Level(
        price=price, method=method, label=label,
        timeframe=tf, direction="resistance",
        temporal_origin="2026-03-07", base_weight=base_weight,
    )


def make_zone(levels: list[Level], width: float = 5.0) -> Zone:
    methods = sorted(set(l.method for l in levels))
    timeframes = sorted(set(l.timeframe for l in levels))
    center = sum(l.price for l in levels) / len(levels)
    return Zone(
        center_price=round(center, 2),
        width=width,
        levels=levels,
        methods=methods,
        timeframes=timeframes,
    )
