from tests.helpers import make_level, make_zone

from confluence_engine.engine.scorer import Scorer


class TestScorer:
    def setup_method(self):
        self.scorer = Scorer(
            method_families={
                "camarilla": "pivot",
                "standard_pivots": "pivot",
                "prior_session": "session",
                "vwap_bands": "volume",
            }
        )

    def test_high_confluence_scores_a_grade(self):
        """4 diverse methods across timeframes -> A-grade."""
        zone = make_zone([
            make_level(6850.0, "camarilla", "H3", "daily"),
            make_level(6851.0, "vwap_bands", "VWAP+1σ", "intraday"),
            make_level(6852.0, "standard_pivots", "R1", "weekly"),
            make_level(6849.0, "prior_session", "PDH", "daily"),
        ])
        scored = self.scorer.score(zone, current_price=6830.0)
        assert scored.grade == "A"
        assert scored.score >= 8.0

    def test_low_confluence_scores_c_grade(self):
        """Single method -> C-grade."""
        zone = make_zone([
            make_level(6850.0, "camarilla", "H3", "daily"),
        ])
        scored = self.scorer.score(zone, current_price=6830.0)
        assert scored.grade == "C"
        assert scored.score < 5.0

    def test_same_family_penalizes_diversity(self):
        """Two methods from same family score lower diversity than two from different."""
        same_family_zone = make_zone([
            make_level(6850.0, "camarilla", "H3"),
            make_level(6851.0, "standard_pivots", "R1"),
        ])
        diff_family_zone = make_zone([
            make_level(6850.0, "camarilla", "H3"),
            make_level(6851.0, "vwap_bands", "VWAP"),
        ])
        scored_same = self.scorer.score(same_family_zone, current_price=6830.0)
        scored_diff = self.scorer.score(diff_family_zone, current_price=6830.0)
        assert scored_diff.method_diversity > scored_same.method_diversity

    def test_higher_timeframe_scores_higher(self):
        """Weekly level contributes more than daily-only."""
        daily_zone = make_zone([
            make_level(6850.0, "camarilla", "H3", "daily"),
            make_level(6851.0, "vwap_bands", "VWAP", "daily"),
        ])
        weekly_zone = make_zone([
            make_level(6850.0, "camarilla", "H3", "weekly"),
            make_level(6851.0, "vwap_bands", "VWAP", "daily"),
        ])
        scored_daily = self.scorer.score(daily_zone, current_price=6830.0)
        scored_weekly = self.scorer.score(weekly_zone, current_price=6830.0)
        assert scored_weekly.timeframe_weight > scored_daily.timeframe_weight

    def test_method_weights_boost_score(self):
        """Method weights from weights.json multiply base_weight in scoring."""
        zone = make_zone([
            make_level(6850.0, "camarilla", "H3", "daily"),
        ])
        # Without weights: base_weight=1.0, weight=1.0 → count_score=1.0
        unweighted = Scorer().score(zone, current_price=6830.0)

        # With weights: camarilla=1.5 → count_score=1.5
        weighted = Scorer(method_weights={"camarilla": 1.5}).score(zone, current_price=6830.0)
        assert weighted.score > unweighted.score

    def test_score_zones_batch(self):
        """Batch scoring returns sorted list."""
        zones = [
            make_zone([make_level(6850.0, "camarilla", "H3")]),
            make_zone([
                make_level(6900.0, "camarilla", "H4"),
                make_level(6901.0, "vwap_bands", "VWAP+2σ"),
                make_level(6899.0, "prior_session", "PWH", "weekly"),
            ]),
        ]
        scored = self.scorer.score_zones(zones, current_price=6830.0)
        assert len(scored) == 2
        assert scored[0].score >= scored[1].score  # sorted desc
