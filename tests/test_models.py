import pytest
from confluence_engine.models import Level, Zone, ScoredZone


class TestLevel:
    def test_create_level(self):
        level = Level(
            price=6850.0,
            method="camarilla",
            label="H3",
            timeframe="daily",
            direction="resistance",
            temporal_origin="2026-03-07",
            base_weight=1.2,
        )
        assert level.price == 6850.0
        assert level.method == "camarilla"
        assert level.direction == "resistance"

    def test_level_rejects_invalid_direction(self):
        with pytest.raises(ValueError):
            Level(
                price=6850.0,
                method="camarilla",
                label="H3",
                timeframe="daily",
                direction="sideways",
                temporal_origin="2026-03-07",
                base_weight=1.2,
            )


class TestZone:
    def test_create_zone_from_levels(self):
        levels = [
            Level(
                price=6850.0, method="camarilla", label="H3",
                timeframe="daily", direction="resistance",
                temporal_origin="2026-03-07", base_weight=1.2,
            ),
            Level(
                price=6852.0, method="standard_pivots", label="R1",
                timeframe="weekly", direction="resistance",
                temporal_origin="2026-03-07", base_weight=1.0,
            ),
        ]
        zone = Zone(
            center_price=6850.9,
            width=3.5,
            levels=levels,
            methods=["camarilla", "standard_pivots"],
            timeframes=["daily", "weekly"],
        )
        assert zone.method_count == 2
        assert len(zone.levels) == 2

    def test_zone_requires_at_least_one_level(self):
        with pytest.raises(ValueError):
            Zone(
                center_price=6850.0,
                width=3.5,
                levels=[],
                methods=[],
                timeframes=[],
            )


class TestScoredZone:
    def test_grade_assignment(self):
        level = Level(
            price=6850.0, method="camarilla", label="H3",
            timeframe="daily", direction="resistance",
            temporal_origin="2026-03-07", base_weight=1.2,
        )
        zone = Zone(
            center_price=6850.0, width=3.5, levels=[level],
            methods=["camarilla"], timeframes=["daily"],
        )
        scored = ScoredZone(
            zone=zone, score=9.2, grade="A",
            method_diversity=1.0, timeframe_weight=2.0, proximity=0.5,
        )
        assert scored.grade == "A"
        assert scored.score == 9.2
