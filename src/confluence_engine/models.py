from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, computed_field, field_validator


class Level(BaseModel):
    """A single price level produced by a method."""

    price: float
    method: str
    label: str
    timeframe: str
    direction: Literal["support", "resistance", "neutral"]
    temporal_origin: str
    base_weight: float


class Zone(BaseModel):
    """A cluster of nearby levels from multiple methods."""

    center_price: float
    width: float
    levels: list[Level]
    methods: list[str]
    timeframes: list[str]

    @computed_field
    @property
    def method_count(self) -> int:
        return len(self.methods)

    @field_validator("levels")
    @classmethod
    def levels_not_empty(cls, v: list[Level]) -> list[Level]:
        if len(v) == 0:
            raise ValueError("Zone must contain at least one level")
        return v


class ScoredZone(BaseModel):
    """A zone with confluence score and grade."""

    zone: Zone
    score: float
    grade: Literal["A", "B", "C"]
    method_diversity: float
    timeframe_weight: float
    proximity: float


# --- API Response Models ---


class LevelResponse(BaseModel):
    price: float
    method: str
    label: str
    timeframe: str
    direction: Literal["support", "resistance", "neutral"]


class ZoneResponse(BaseModel):
    center_price: float
    width: float
    score: float
    grade: Literal["A", "B", "C"]
    method_count: int
    methods: list[str]
    timeframes: list[str]
    method_diversity: float
    levels: list[LevelResponse]

    @classmethod
    def from_scored_zone(cls, sz: ScoredZone) -> ZoneResponse:
        return cls(
            center_price=sz.zone.center_price,
            width=sz.zone.width,
            score=sz.score,
            grade=sz.grade,
            method_count=sz.zone.method_count,
            methods=sz.zone.methods,
            timeframes=sz.zone.timeframes,
            method_diversity=sz.method_diversity,
            levels=[
                LevelResponse(
                    price=lv.price,
                    method=lv.method,
                    label=lv.label,
                    timeframe=lv.timeframe,
                    direction=lv.direction,
                )
                for lv in sz.zone.levels
            ],
        )


class DataAgeResponse(BaseModel):
    timeframe: str
    age_seconds: float | None


class MetaResponse(BaseModel):
    symbol: str
    computed_at: str
    methods_active: int
    zone_count: int
    data_age: list[DataAgeResponse] = []
    regime: str | None = None


class ZonesApiResponse(BaseModel):
    zones: list[ZoneResponse]
    meta: MetaResponse


class MethodResponse(BaseModel):
    name: str
    family: str
    weight: float
    effective_weight: float | None = None


class MethodsApiResponse(BaseModel):
    methods: list[MethodResponse]


class OHLCVBar(BaseModel):
    time: str
    open: float
    high: float
    low: float
    close: float
    volume: float


class SymbolResponse(BaseModel):
    symbol: str
    name: str


# --- Range Analysis Response Models ---


class RangeResponse(BaseModel):
    symbol: str
    range_score: float
    range_pct: float
    bollinger_width: float
    atr_pct: float
    mean_reversion: float
    days_in_range: int
    range_high: float
    range_low: float
    gravity_center: float
    suggested_structure: str
    regime: str | None = None
    next_earnings: str | None = None
    earnings_warning: str | None = None


class LegResponse(BaseModel):
    type: str
    strike: float
    premium: float
    dte: int
    delta: float = 0.0
    theta: float = 0.0


class StructureResponse(BaseModel):
    structure: str
    legs: list[LegResponse]
    dte: int
    net_credit: float = 0.0
    net_debit: float = 0.0
    max_profit: float = 0.0
    max_loss: float = 0.0
    breakevens: list[float] = []
    payoff_curve: list[list[float]] = []
    risk_reward_ratio: float = 0.0
    probability_of_profit: float = 0.0
    total_delta: float = 0.0
    total_theta: float = 0.0


# --- Regime Detection Models ---

Regime = Literal["trending", "ranging", "volatile", "compressed"]


class RegimeState(BaseModel):
    """Detected market regime with indicator values."""

    model_config = ConfigDict(frozen=True)

    regime: Regime
    adx: float
    atr_ratio: float  # current ATR / SMA(ATR, 20)
    ma_aligned: bool


# --- Regime Config Models ---


class DetectionConfig(BaseModel):
    adx_trending_threshold: float = 25.0
    adx_ranging_threshold: float = 20.0
    atr_volatile_threshold: float = 1.3
    atr_compressed_threshold: float = 0.7
    ma_periods: list[int] = [9, 21, 50]
    min_bars: int = 40

    @field_validator("adx_trending_threshold")
    @classmethod
    def adx_trending_sane(cls, v: float) -> float:
        if not (10.0 <= v <= 50.0):
            raise ValueError(f"adx_trending_threshold must be 10-50, got {v}")
        return v

    @field_validator("atr_volatile_threshold")
    @classmethod
    def atr_volatile_sane(cls, v: float) -> float:
        if not (1.0 < v <= 5.0):
            raise ValueError(f"atr_volatile_threshold must be >1.0 and <=5.0, got {v}")
        return v


class ZoneWidthConfig(BaseModel):
    base_multiplier: float = 0.15
    volatile_scale: float = 1.5
    compressed_scale: float = 0.7
    floor: float = 1.0

    @field_validator("floor")
    @classmethod
    def floor_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError(f"Zone width floor must be positive, got {v}")
        return v


class GradingConfig(BaseModel):
    mode: Literal["fixed", "percentile"] = "percentile"
    a_percentile: float = 0.15
    b_percentile: float = 0.50
    min_score_a: float = 5.0
    min_score_b: float = 3.0
    min_zones: int = 10


class RegimeConfig(BaseModel):
    """Top-level config for regime detection and adaptive parameters."""

    detection: DetectionConfig = DetectionConfig()
    modulation: dict[str, dict[str, float]] = {}
    zone_width: ZoneWidthConfig = ZoneWidthConfig()
    grading: GradingConfig = GradingConfig()

    @field_validator("modulation")
    @classmethod
    def validate_multipliers(cls, v: dict) -> dict:
        for regime_name, methods in v.items():
            for method, mult in methods.items():
                if not (0.1 <= mult <= 5.0):
                    raise ValueError(
                        f"Multiplier for {method} in {regime_name} must be 0.1-5.0, got {mult}"
                    )
        return v
