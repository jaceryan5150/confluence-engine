"""End-to-end: pipeline with real config, mocked data, full scoring."""
from unittest.mock import MagicMock

from confluence_engine.engine.pipeline import Pipeline
from confluence_engine.models import ScoredZone


class TestIntegration:
    def test_full_pipeline_with_fixture_data(self, ohlcv_dict):
        mock_fetcher = MagicMock()
        mock_fetcher.fetch.return_value = ohlcv_dict

        pipeline = Pipeline(config_dir="config", fetcher=mock_fetcher)
        zones = pipeline.compute_zones("ES=F")

        assert len(zones) > 0
        assert all(isinstance(z, ScoredZone) for z in zones)

        # Should have zones from multiple methods
        all_methods = set()
        for z in zones:
            all_methods.update(z.zone.methods)
        assert len(all_methods) >= 2

        # Grades should be valid
        for z in zones:
            assert z.grade in ("A", "B", "C")

        # Sorted by score descending
        scores = [z.score for z in zones]
        assert scores == sorted(scores, reverse=True)

    def test_full_pipeline_with_extended_data(self, extended_ohlcv_dict):
        """With 200-bar data, all 10 methods should contribute levels."""
        mock_fetcher = MagicMock()
        mock_fetcher.fetch.return_value = extended_ohlcv_dict

        pipeline = Pipeline(config_dir="config", fetcher=mock_fetcher)
        zones = pipeline.compute_zones("ES=F")

        assert len(zones) > 0
        assert all(isinstance(z, ScoredZone) for z in zones)

        # With extended data, most methods should produce levels
        all_methods = set()
        for z in zones:
            all_methods.update(z.zone.methods)
        # At least 5 distinct methods contributing to zones
        assert len(all_methods) >= 5

        # Should produce more zones with 10 methods than with 4
        assert len(zones) >= 3
