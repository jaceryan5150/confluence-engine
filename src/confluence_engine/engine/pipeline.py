from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pandas_ta as ta
import yaml

from confluence_engine.data.fetcher import DataFetcher
from confluence_engine.engine.clusterer import Clusterer
from confluence_engine.engine.detector import detect_regime
from confluence_engine.engine.modulator import modulate_weights
from confluence_engine.engine.scorer import Scorer
from confluence_engine.methods.registry import MethodRegistry
from confluence_engine.models import Level, RegimeConfig, RegimeState, ScoredZone


class PipelineResult:
    """Holds scored zones plus per-timeframe data age and regime metadata."""

    def __init__(self, zones: list[ScoredZone],
                 data_age: dict[str, float | None],
                 regime: RegimeState | None = None):
        self.zones = zones
        self.data_age = data_age
        self.regime = regime


class Pipeline:
    """Orchestrates: fetch -> compute levels -> cluster -> score."""

    def __init__(self, config_dir: str = "config", fetcher: DataFetcher | None = None):
        self.config_dir = Path(config_dir)
        self.fetcher = fetcher

        # Load configs
        methods_path = self.config_dir / "methods.yaml"
        self.registry = MethodRegistry(config_path=str(methods_path))

        with open(methods_path) as f:
            self._methods_config = yaml.safe_load(f) or {}

        # Extract data_sources config (not a method)
        self.data_sources = self._methods_config.pop("data_sources", {})

        # Wire data_sources into fetcher if not already set
        if self.fetcher and not self.fetcher.data_sources:
            self.fetcher.data_sources = self.data_sources

        # Build method families map for scorer
        self.method_families = {
            name: cfg.get("family", name)
            for name, cfg in self._methods_config.items()
        }

        # Load method weights from weights.json
        self.method_weights = self._load_weights()

        # Load regime config
        regime_path = self.config_dir / "regime.yaml"
        if regime_path.exists():
            with open(regime_path) as f:
                regime_raw = yaml.safe_load(f) or {}
            self.regime_config = RegimeConfig(**regime_raw)
        else:
            self.regime_config = RegimeConfig()

    def compute_zones(self, symbol: str) -> list[ScoredZone]:
        return self._run(symbol, force=False).zones

    def recompute(self, symbol: str) -> list[ScoredZone]:
        return self._run(symbol, force=True).zones

    def compute_zones_with_age(self, symbol: str) -> PipelineResult:
        return self._run(symbol, force=False)

    def recompute_with_age(self, symbol: str) -> PipelineResult:
        return self._run(symbol, force=True)

    def _run(self, symbol: str, force: bool = False) -> PipelineResult:
        # Collect all timeframes needed
        all_timeframes = set()
        for method in self.registry.get_enabled_methods():
            config = self._methods_config.get(method.name, {})
            for tf_name in config.get("timeframes", ["daily"]):
                all_timeframes.add(tf_name)

        # Fetch data
        ohlcv = self.fetcher.fetch(symbol, list(all_timeframes), force=force)

        # Collect data ages per timeframe
        data_age: dict[str, float | None] = {}
        for tf_name in all_timeframes:
            data_age[tf_name] = self.fetcher.cache.data_age_seconds(symbol, tf_name)

        # Compute shared ATR once
        daily_df = ohlcv.get("daily")
        atr_series = None
        current_atr = 0.0
        if daily_df is not None and len(daily_df) >= 14:
            atr_series = ta.atr(daily_df["high"], daily_df["low"], daily_df["close"], length=14)
            if atr_series is not None and not atr_series.empty:
                last_atr = atr_series.iloc[-1]
                if pd.notna(last_atr):
                    current_atr = float(last_atr)

        # Detect regime
        regime = detect_regime(daily_df, self.regime_config.detection, atr_series=atr_series)

        # Modulate weights
        effective_weights = modulate_weights(
            regime, self.method_weights, self.regime_config.modulation,
        )

        # Compute adaptive zone width
        zone_width = self._compute_zone_width(current_atr, regime)

        # Compute levels from all methods
        all_levels: list[Level] = []
        for method in self.registry.get_enabled_methods():
            levels = method.compute_levels(ohlcv)
            all_levels.extend(levels)

        # Cluster and score
        clusterer = Clusterer(zone_width=zone_width)
        zones = clusterer.cluster(all_levels)

        current_price = self._get_current_price(ohlcv)
        scorer = Scorer(
            method_families=self.method_families,
            method_weights=effective_weights,
        )
        scored = scorer.score_zones(zones, current_price)

        # Calibrate grades
        scored = scorer.calibrate_grades(scored, self.regime_config.grading)

        return PipelineResult(zones=scored, data_age=data_age, regime=regime)

    def fetch_ohlcv(self, symbol: str, force: bool = False) -> dict[str, pd.DataFrame]:
        """Fetch OHLCV data for a symbol — used by range analyzer to reuse cached data."""
        all_timeframes = set()
        for method in self.registry.get_enabled_methods():
            config = self._methods_config.get(method.name, {})
            for tf_name in config.get("timeframes", ["daily"]):
                all_timeframes.add(tf_name)
        return self.fetcher.fetch(symbol, list(all_timeframes), force=force)

    def _load_weights(self) -> dict[str, float]:
        weights_path = self.config_dir / "weights.json"
        if not weights_path.exists():
            return {}
        with open(weights_path) as f:
            data = json.load(f)
        return {k: v for k, v in data.items() if k != "_meta" and isinstance(v, (int, float))}

    def _compute_zone_width(self, current_atr: float, regime: RegimeState) -> float:
        if current_atr <= 0:
            return 5.0
        base = current_atr * self.regime_config.zone_width.base_multiplier
        if regime.regime == "volatile":
            base *= self.regime_config.zone_width.volatile_scale
        elif regime.regime == "compressed":
            base *= self.regime_config.zone_width.compressed_scale
        return max(base, self.regime_config.zone_width.floor)

    def _get_current_price(self, ohlcv: dict[str, pd.DataFrame]) -> float:
        for tf in ["intraday", "daily"]:
            df = ohlcv.get(tf)
            if df is not None and not df.empty:
                return float(df.iloc[-1]["close"])
        return 0.0
