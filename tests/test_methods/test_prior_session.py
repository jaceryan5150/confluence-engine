from confluence_engine.methods.prior_session import PriorSession


class TestPriorSession:
    def setup_method(self):
        self.method = PriorSession(config={
            "base_weight": 1.0,
            "family": "session",
            "timeframes": ["daily"],
            "sessions": ["prior_day", "prior_week", "prior_month"],
        })

    def test_prior_day_levels(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        pd_levels = [l for l in levels if l.label.startswith("PD")]

        # Second-to-last daily bar: H=6860, L=6810, C=6825
        pdh = next(l for l in pd_levels if l.label == "PDH")
        pdl = next(l for l in pd_levels if l.label == "PDL")
        pdc = next(l for l in pd_levels if l.label == "PDC")

        assert pdh.price == 6860.0
        assert pdl.price == 6810.0
        assert pdc.price == 6825.0

    def test_prior_week_levels(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        pw_levels = [l for l in levels if l.label.startswith("PW")]

        # weekly fixture has 2 bars, prior week: H=6860, L=6750, C=6820
        pwh = next(l for l in pw_levels if l.label == "PWH")
        pwl = next(l for l in pw_levels if l.label == "PWL")

        assert pwh.price == 6860.0
        assert pwl.price == 6750.0

    def test_produces_correct_level_count(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        # prior_day: 3 (PDH, PDL, PDC)
        # prior_week: 3 (PWH, PWL, PWC)
        # prior_month: 3 (PMH, PML, PMC)
        assert len(levels) == 9

    def test_directions_correct(self, ohlcv_dict):
        levels = self.method.compute_levels(ohlcv_dict)
        highs = [l for l in levels if l.label.endswith("H")]
        lows = [l for l in levels if l.label.endswith("L")]
        closes = [l for l in levels if l.label.endswith("C")]
        assert all(l.direction == "resistance" for l in highs)
        assert all(l.direction == "support" for l in lows)
        assert all(l.direction == "neutral" for l in closes)
