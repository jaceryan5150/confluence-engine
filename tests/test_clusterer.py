from tests.helpers import make_level

from confluence_engine.engine.clusterer import Clusterer


class TestClusterer:
    def setup_method(self):
        self.clusterer = Clusterer(zone_width=5.0)

    def test_levels_within_width_cluster_together(self):
        levels = [
            make_level(6850.0, "camarilla", "H3"),
            make_level(6852.0, "standard_pivots", "R1"),
            make_level(6851.0, "prior_session", "PDH"),
        ]
        zones = self.clusterer.cluster(levels)
        assert len(zones) == 1
        assert zones[0].method_count == 3

    def test_distant_levels_form_separate_zones(self):
        levels = [
            make_level(6850.0, "camarilla", "H3"),
            make_level(6900.0, "standard_pivots", "R2"),
        ]
        zones = self.clusterer.cluster(levels)
        assert len(zones) == 2

    def test_center_is_weight_adjusted(self):
        levels = [
            make_level(6850.0, "camarilla", "H3", base_weight=2.0),
            make_level(6854.0, "standard_pivots", "R1", base_weight=1.0),
        ]
        zones = self.clusterer.cluster(levels)
        # Weighted avg: (6850*2 + 6854*1) / 3 = 6851.33
        assert abs(zones[0].center_price - 6851.33) < 0.01

    def test_empty_input_returns_empty(self):
        zones = self.clusterer.cluster([])
        assert zones == []

    def test_single_level_forms_zone(self):
        levels = [make_level(6850.0)]
        zones = self.clusterer.cluster(levels)
        assert len(zones) == 1
        assert zones[0].method_count == 1

    def test_methods_list_is_unique(self):
        levels = [
            make_level(6850.0, "camarilla", "H3"),
            make_level(6851.0, "camarilla", "H4"),  # same method, different label
        ]
        zones = self.clusterer.cluster(levels)
        assert zones[0].method_count == 1
        assert zones[0].methods == ["camarilla"]

    def test_timeframes_list_is_unique(self):
        levels = [
            make_level(6850.0, "camarilla", "H3", "daily"),
            make_level(6851.0, "standard_pivots", "R1", "daily"),
            make_level(6852.0, "prior_session", "PWH", "weekly"),
        ]
        zones = self.clusterer.cluster(levels)
        assert set(zones[0].timeframes) == {"daily", "weekly"}

    def test_zones_sorted_by_price(self):
        levels = [
            make_level(6900.0, "a"),
            make_level(6800.0, "b"),
            make_level(6850.0, "c"),
        ]
        zones = self.clusterer.cluster(levels)
        prices = [z.center_price for z in zones]
        assert prices == sorted(prices)
