from unittest.mock import MagicMock, ANY

from confluence_engine.engine.pipeline import Pipeline
from confluence_engine.models import ScoredZone


class TestPipeline:
    def test_compute_zones_returns_scored_zones(self, ohlcv_dict):
        """Integration: pipeline produces scored zones from OHLCV data."""
        mock_fetcher = MagicMock()
        mock_fetcher.fetch.return_value = ohlcv_dict

        pipeline = Pipeline(
            config_dir="config",
            fetcher=mock_fetcher,
        )
        zones = pipeline.compute_zones("ES=F")

        assert isinstance(zones, list)
        assert len(zones) > 0
        assert all(isinstance(z, ScoredZone) for z in zones)

    def test_zones_sorted_by_score_descending(self, ohlcv_dict):
        mock_fetcher = MagicMock()
        mock_fetcher.fetch.return_value = ohlcv_dict

        pipeline = Pipeline(config_dir="config", fetcher=mock_fetcher)
        zones = pipeline.compute_zones("ES=F")

        scores = [z.score for z in zones]
        assert scores == sorted(scores, reverse=True)

    def test_zones_have_valid_grades(self, ohlcv_dict):
        mock_fetcher = MagicMock()
        mock_fetcher.fetch.return_value = ohlcv_dict

        pipeline = Pipeline(config_dir="config", fetcher=mock_fetcher)
        zones = pipeline.compute_zones("ES=F")

        for zone in zones:
            assert zone.grade in ("A", "B", "C")

    def test_recompute_forces_fresh_fetch(self, ohlcv_dict):
        mock_fetcher = MagicMock()
        mock_fetcher.fetch.return_value = ohlcv_dict

        pipeline = Pipeline(config_dir="config", fetcher=mock_fetcher)
        pipeline.recompute("ES=F")

        mock_fetcher.fetch.assert_called_once_with("ES=F", ANY, force=True)
