from __future__ import annotations

from confluence_engine.engine.scorer import Scorer
from confluence_engine.models import GradingConfig, Level, ScoredZone, Zone


def _make_scored_zone(score: float, grade: str = "B") -> ScoredZone:
    """Create a minimal ScoredZone with the given score and grade."""
    level = Level(
        price=6800.0 + score * 10,
        method="camarilla",
        label="test",
        timeframe="daily",
        direction="neutral",
        temporal_origin="2026-03-07",
        base_weight=1.0,
    )
    zone = Zone(
        center_price=level.price,
        width=3.0,
        levels=[level],
        methods=["camarilla"],
        timeframes=["daily"],
    )
    return ScoredZone(
        zone=zone,
        score=score,
        grade=grade,
        method_diversity=0.5,
        timeframe_weight=1.0,
        proximity=0.3,
    )


class TestCalibrateGrades:
    """Tests for Scorer.calibrate_grades() percentile-based regrading."""

    def test_percentile_grading_basic(self):
        """Top ~15% get A, next ~35% get B, rest get C."""
        scorer = Scorer()
        # 20 zones with scores from 10.0 (highest) down to 2.0 (descending order)
        scored = [_make_scored_zone(10.0 - i * (8.0 / 19)) for i in range(20)]
        config = GradingConfig()  # defaults: a_percentile=0.15, b_percentile=0.50

        result = scorer.calibrate_grades(scored, config)

        grades = [sz.grade for sz in result]
        a_count = grades.count("A")
        b_count = grades.count("B")
        c_count = grades.count("C")

        # Top 15% of 20 = 3 zones eligible for A (index 0,1,2)
        # But must also meet min_score_a=5.0
        assert a_count >= 1, "Should have at least one A grade"
        assert b_count >= 1, "Should have at least one B grade"
        assert c_count >= 1, "Should have at least one C grade"
        assert a_count + b_count + c_count == 20

    def test_floor_enforcement(self):
        """Zones scoring 3.0-4.5 should never get A when min_score_a=5.0."""
        scorer = Scorer()
        scored = [_make_scored_zone(4.5 - i * (1.5 / 19)) for i in range(20)]
        config = GradingConfig(min_score_a=5.0)

        result = scorer.calibrate_grades(scored, config)

        grades = [sz.grade for sz in result]
        assert "A" not in grades, "No zone scoring below 5.0 should get grade A"

    def test_a_greater_than_b_invariant(self):
        """When percentile math produces a_threshold <= b_threshold, invariant enforces A > B."""
        scorer = Scorer()
        # All zones with very similar scores — percentile math may collapse thresholds
        scored = [_make_scored_zone(5.0 + i * 0.01) for i in range(19, -1, -1)]
        config = GradingConfig(
            a_percentile=0.15,
            b_percentile=0.50,
            min_score_a=3.0,
            min_score_b=3.0,
        )

        result = scorer.calibrate_grades(scored, config)

        # Verify no zone has grade A with a lower score than a zone with grade B
        a_scores = [sz.score for sz in result if sz.grade == "A"]
        b_scores = [sz.score for sz in result if sz.grade == "B"]
        if a_scores and b_scores:
            assert min(a_scores) > max(b_scores), (
                f"A-grade min ({min(a_scores)}) must exceed B-grade max ({max(b_scores)})"
            )

    def test_skip_below_min_zones(self):
        """With fewer zones than min_zones, grades should remain unchanged."""
        scorer = Scorer()
        original_grades = ["A", "B", "C", "B", "C"]
        scored = [_make_scored_zone(10.0 - i, grade=g) for i, g in enumerate(original_grades)]
        config = GradingConfig(min_zones=10)

        result = scorer.calibrate_grades(scored, config)

        result_grades = [sz.grade for sz in result]
        assert result_grades == original_grades, "Grades should be unchanged below min_zones"

    def test_fixed_mode_skips(self):
        """Config with mode='fixed' should return zones unchanged."""
        scorer = Scorer()
        original_grades = ["A", "B", "C", "B", "A"]
        scored = [_make_scored_zone(10.0 - i, grade=g) for i, g in enumerate(original_grades)]
        config = GradingConfig(mode="fixed")

        result = scorer.calibrate_grades(scored, config)

        result_grades = [sz.grade for sz in result]
        assert result_grades == original_grades, "Grades should be unchanged in fixed mode"
