from confluence_engine.methods.standard_pivots import StandardPivots
from confluence_engine.models import Level


class TestStandardPivots:
    def setup_method(self):
        self.method = StandardPivots(config={
            "base_weight": 1.0,
            "family": "pivot",
            "timeframes": ["daily", "weekly", "monthly"],
        })

    def test_daily_pivot_levels(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        daily_levels = [l for l in levels if l.timeframe == "daily"]

        # Using last daily bar: H=6855, L=6805, C=6840
        pp = (6855 + 6805 + 6840) / 3  # 6833.33
        r1 = 2 * pp - 6805              # 6861.67
        s1 = 2 * pp - 6855              # 6811.67

        pp_level = next(l for l in daily_levels if l.label == "PP")
        assert abs(pp_level.price - pp) < 0.01

        r1_level = next(l for l in daily_levels if l.label == "R1")
        assert abs(r1_level.price - r1) < 0.01

        s1_level = next(l for l in daily_levels if l.label == "S1")
        assert abs(s1_level.price - s1) < 0.01

    def test_produces_7_levels_per_timeframe(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        daily_levels = [l for l in levels if l.timeframe == "daily"]
        # PP, R1, R2, R3, S1, S2, S3 = 7 levels
        assert len(daily_levels) == 7

    def test_all_levels_have_correct_metadata(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        for level in levels:
            assert level.method == "standard_pivots"
            assert level.base_weight == 1.0
            assert isinstance(level, Level)

    def test_multi_timeframe_output(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        timeframes = {l.timeframe for l in levels}
        assert "daily" in timeframes
        assert "weekly" in timeframes
        assert "monthly" in timeframes

    def test_missing_timeframe_skipped_gracefully(self, daily_ohlcv):
        partial = {"daily": daily_ohlcv}  # no weekly, no monthly
        levels = self.method.compute_levels(partial)
        assert len(levels) > 0
        assert all(l.timeframe == "daily" for l in levels)

    def test_resistance_and_support_directions(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        daily_levels = [l for l in levels if l.timeframe == "daily"]
        r_levels = [l for l in daily_levels if l.direction == "resistance"]
        s_levels = [l for l in daily_levels if l.direction == "support"]
        n_levels = [l for l in daily_levels if l.direction == "neutral"]
        assert len(r_levels) == 3  # R1, R2, R3
        assert len(s_levels) == 3  # S1, S2, S3
        assert len(n_levels) == 1  # PP
