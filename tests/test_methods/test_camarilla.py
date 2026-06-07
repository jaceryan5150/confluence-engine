from confluence_engine.methods.camarilla import Camarilla


class TestCamarilla:
    def setup_method(self):
        self.method = Camarilla(config={
            "base_weight": 1.2,
            "family": "pivot",
            "timeframes": ["daily", "weekly"],
        })

    def test_daily_camarilla_levels(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]

        # Last daily bar: H=6855, L=6805, C=6840
        h, l, c = 6855.0, 6805.0, 6840.0
        rng = h - l  # 50

        h3 = c + rng * 1.1 / 4   # 6840 + 13.75 = 6853.75
        l3 = c - rng * 1.1 / 4   # 6840 - 13.75 = 6826.25
        h4 = c + rng * 1.1 / 2   # 6840 + 27.5 = 6867.5
        l4 = c - rng * 1.1 / 2   # 6840 - 27.5 = 6812.5

        h3_level = next(l for l in daily if l.label == "H3")
        assert abs(h3_level.price - h3) < 0.01

        l3_level = next(l for l in daily if l.label == "L3")
        assert abs(l3_level.price - l3) < 0.01

        h4_level = next(l for l in daily if l.label == "H4")
        assert abs(h4_level.price - h4) < 0.01

        l4_level = next(l for l in daily if l.label == "L4")
        assert abs(l4_level.price - l4) < 0.01

    def test_produces_8_levels_per_timeframe(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]
        # H1-H4, L1-L4 = 8 levels
        assert len(daily) == 8

    def test_h_levels_are_resistance(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]
        h_levels = [l for l in daily if l.label.startswith("H")]
        assert all(l.direction == "resistance" for l in h_levels)

    def test_l_levels_are_support(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        daily = [l for l in levels if l.timeframe == "daily"]
        l_levels = [l for l in daily if l.label.startswith("L")]
        assert all(l.direction == "support" for l in l_levels)

    def test_weight_from_config(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        assert all(l.base_weight == 1.2 for l in levels)
