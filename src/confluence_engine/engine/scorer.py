from __future__ import annotations

from confluence_engine.models import GradingConfig, ScoredZone, Zone

TIMEFRAME_WEIGHTS = {
    "monthly": 3.0,
    "weekly": 2.0,
    "daily": 1.0,
    "intraday": 0.5,
}


class Scorer:
    """Scores zones by confluence: method count, diversity, timeframe, freshness."""

    def __init__(
        self,
        method_families: dict[str, str] | None = None,
        method_weights: dict[str, float] | None = None,
    ):
        self.method_families = method_families or {}
        self.method_weights = method_weights or {}

    def score(self, zone: Zone, current_price: float) -> ScoredZone:
        weighted_count = sum(
            self.method_weights.get(lv.method, 1.0) * lv.base_weight
            for lv in zone.levels
        )
        method_count_score = weighted_count
        diversity = self._method_diversity(zone)
        diversity_score = diversity * 1.5
        tf_weight = self._timeframe_weight(zone)
        tf_score = tf_weight * 2.0
        proximity = self._proximity(zone, current_price)
        proximity_score = proximity * 0.5

        total = method_count_score + diversity_score + tf_score + proximity_score

        if total >= 8.0:
            grade = "A"
        elif total >= 5.0:
            grade = "B"
        else:
            grade = "C"

        return ScoredZone(
            zone=zone,
            score=round(total, 2),
            grade=grade,
            method_diversity=round(diversity, 3),
            timeframe_weight=round(tf_weight, 3),
            proximity=round(proximity, 3),
        )

    def score_zones(self, zones: list[Zone], current_price: float) -> list[ScoredZone]:
        scored = [self.score(zone, current_price) for zone in zones]
        scored.sort(key=lambda s: s.score, reverse=True)
        return scored

    def calibrate_grades(self, scored: list[ScoredZone], config: GradingConfig) -> list[ScoredZone]:
        """Regrade zones using percentile-based thresholds with absolute score floors.

        Zones must already be sorted by score descending (from score_zones()).
        If mode is not 'percentile' or fewer than min_zones, returns unchanged.
        """
        if config.mode != "percentile" or len(scored) < config.min_zones:
            return scored

        scores = [sz.score for sz in scored]
        n = len(scores)
        a_idx = max(0, int(n * config.a_percentile) - 1)
        b_idx = max(0, int(n * config.b_percentile) - 1)
        a_threshold = max(scores[a_idx], config.min_score_a)
        b_threshold = max(scores[b_idx], config.min_score_b)

        # Enforce A > B ordering invariant
        if a_threshold <= b_threshold:
            a_threshold = b_threshold + 0.5

        regraded = []
        for sz in scored:
            if sz.score >= a_threshold:
                grade = "A"
            elif sz.score >= b_threshold:
                grade = "B"
            else:
                grade = "C"
            regraded.append(sz.model_copy(update={"grade": grade}))
        return regraded

    def _method_diversity(self, zone: Zone) -> float:
        if zone.method_count <= 1:
            return 0.0
        families = set()
        for method_name in zone.methods:
            family = self.method_families.get(method_name, method_name)
            families.add(family)
        return len(families) / zone.method_count

    def _timeframe_weight(self, zone: Zone) -> float:
        if not zone.timeframes:
            return 0.0
        return max(TIMEFRAME_WEIGHTS.get(tf, 0.5) for tf in zone.timeframes)

    def _proximity(self, zone: Zone, current_price: float) -> float:
        if current_price == 0:
            return 0.5
        distance_pct = abs(zone.center_price - current_price) / current_price
        return min(distance_pct * 100, 1.0)
