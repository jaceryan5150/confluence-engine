from __future__ import annotations

from confluence_engine.models import Level, Zone


class Clusterer:
    """Groups nearby levels into zones using sliding-window density clustering."""

    def __init__(self, zone_width: float = 5.0):
        self.zone_width = zone_width

    def cluster(self, levels: list[Level]) -> list[Zone]:
        if not levels:
            return []

        sorted_levels = sorted(levels, key=lambda l: l.price)
        clusters: list[list[Level]] = []
        current_cluster: list[Level] = [sorted_levels[0]]

        for level in sorted_levels[1:]:
            cluster_center = self._weighted_center(current_cluster)
            if abs(level.price - cluster_center) <= self.zone_width:
                current_cluster.append(level)
            else:
                clusters.append(current_cluster)
                current_cluster = [level]

        clusters.append(current_cluster)

        return [self._make_zone(c) for c in clusters]

    def _weighted_center(self, levels: list[Level]) -> float:
        total_weight = sum(l.base_weight for l in levels)
        if total_weight == 0:
            return sum(l.price for l in levels) / len(levels)
        return sum(l.price * l.base_weight for l in levels) / total_weight

    def _make_zone(self, levels: list[Level]) -> Zone:
        methods = sorted(set(l.method for l in levels))
        timeframes = sorted(set(l.timeframe for l in levels))
        return Zone(
            center_price=round(self._weighted_center(levels), 2),
            width=self.zone_width,
            levels=levels,
            methods=methods,
            timeframes=timeframes,
        )
