from unittest.mock import MagicMock

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from confluence_engine.api.app import create_app
from confluence_engine.engine.pipeline import PipelineResult
from confluence_engine.models import Level, ScoredZone, Zone


@pytest.fixture
def mock_scored_zones():
    level = Level(
        price=6850.0, method="camarilla", label="H3",
        timeframe="daily", direction="resistance",
        temporal_origin="2026-03-07", base_weight=1.2,
    )
    zone = Zone(
        center_price=6850.0, width=3.5, levels=[level],
        methods=["camarilla"], timeframes=["daily"],
    )
    return [ScoredZone(
        zone=zone, score=5.5, grade="B",
        method_diversity=0.0, timeframe_weight=1.0, proximity=0.3,
    )]


def _mock_pipeline(mock_scored_zones, *, raise_on=None, raise_error=None):
    """Build a mock pipeline with compute_zones_with_age / recompute_with_age."""
    mock_pipeline = MagicMock()
    result = PipelineResult(
        zones=mock_scored_zones,
        data_age={"daily": 120.5, "intraday": None},
    )
    mock_pipeline.compute_zones_with_age.return_value = result
    mock_pipeline.recompute_with_age.return_value = result

    if raise_on and raise_error:
        getattr(mock_pipeline, raise_on).side_effect = raise_error

    return mock_pipeline


@pytest.fixture
def client(mock_scored_zones):
    mock_pipeline = _mock_pipeline(mock_scored_zones)
    app = create_app(pipeline=mock_pipeline)
    return TestClient(app)


class TestZonesEndpoint:
    def test_get_zones(self, client):
        resp = client.get("/api/zones/ES=F")
        assert resp.status_code == 200
        data = resp.json()
        assert "zones" in data
        assert "meta" in data
        assert len(data["zones"]) == 1

    def test_zone_response_shape(self, client):
        resp = client.get("/api/zones/ES=F")
        zone = resp.json()["zones"][0]
        assert "center_price" in zone
        assert "score" in zone
        assert "grade" in zone
        assert "methods" in zone
        assert "levels" in zone

    def test_meta_includes_data_age(self, client):
        resp = client.get("/api/zones/ES=F")
        meta = resp.json()["meta"]
        assert "data_age" in meta
        ages = meta["data_age"]
        assert isinstance(ages, list)
        assert any(a["timeframe"] == "daily" for a in ages)


class TestMethodsEndpoint:
    def test_get_methods(self, client):
        resp = client.get("/api/methods")
        assert resp.status_code == 200
        data = resp.json()
        assert "methods" in data
        assert isinstance(data["methods"], list)


class TestRecomputeEndpoint:
    def test_recompute(self, client):
        resp = client.post("/api/recompute/ES=F")
        assert resp.status_code == 200
        data = resp.json()
        assert "zones" in data


class TestErrorHandling:
    def test_connection_error_returns_502(self, mock_scored_zones):
        mock_pipeline = _mock_pipeline(
            mock_scored_zones,
            raise_on="compute_zones_with_age",
            raise_error=ConnectionError("connection refused"),
        )
        app = create_app(pipeline=mock_pipeline)
        client = TestClient(app)
        resp = client.get("/api/zones/ES=F")
        assert resp.status_code == 502
        assert "unavailable" in resp.json()["detail"].lower()

    def test_timeout_error_returns_502(self, mock_scored_zones):
        mock_pipeline = _mock_pipeline(
            mock_scored_zones,
            raise_on="recompute_with_age",
            raise_error=TimeoutError("request timed out"),
        )
        app = create_app(pipeline=mock_pipeline)
        client = TestClient(app)
        resp = client.post("/api/recompute/ES=F")
        assert resp.status_code == 502

    def test_value_error_returns_400(self, mock_scored_zones):
        mock_pipeline = _mock_pipeline(
            mock_scored_zones,
            raise_on="compute_zones_with_age",
            raise_error=ValueError("Unknown symbol: FAKE"),
        )
        app = create_app(pipeline=mock_pipeline)
        client = TestClient(app)
        resp = client.get("/api/zones/FAKE")
        assert resp.status_code == 400
        assert "FAKE" in resp.json()["detail"]


class TestSymbolsEndpoint:
    def test_get_symbols(self):
        mock_pipeline = MagicMock()
        symbols = [
            {"symbol": "ES=F", "name": "E-mini S&P 500"},
            {"symbol": "NQ=F", "name": "E-mini Nasdaq 100"},
        ]
        app = create_app(pipeline=mock_pipeline, symbols=symbols)
        client = TestClient(app)
        resp = client.get("/api/symbols")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2
        assert data[0]["symbol"] == "ES=F"
        assert data[0]["name"] == "E-mini S&P 500"

    def test_get_symbols_empty(self):
        mock_pipeline = MagicMock()
        app = create_app(pipeline=mock_pipeline, symbols=[])
        client = TestClient(app)
        resp = client.get("/api/symbols")
        assert resp.status_code == 200
        assert resp.json() == []


class TestOHLCVEndpoint:
    def test_get_ohlcv(self):
        mock_pipeline = MagicMock()
        dates = pd.date_range("2026-03-01", periods=3, freq="B")
        df = pd.DataFrame({
            "open": [100.0, 101.0, 102.0],
            "high": [105.0, 106.0, 107.0],
            "low": [99.0, 100.0, 101.0],
            "close": [104.0, 105.0, 106.0],
            "volume": [1000, 1100, 1200],
        }, index=dates)
        mock_pipeline.fetcher.fetch.return_value = {"daily": df}

        app = create_app(pipeline=mock_pipeline)
        client = TestClient(app)
        resp = client.get("/api/ohlcv/SPY")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 3
        assert data[0]["open"] == 100.0
        assert data[2]["close"] == 106.0
        assert "time" in data[0]

    def test_ohlcv_empty_data(self):
        mock_pipeline = MagicMock()
        mock_pipeline.fetcher.fetch.return_value = {"daily": pd.DataFrame()}

        app = create_app(pipeline=mock_pipeline)
        client = TestClient(app)
        resp = client.get("/api/ohlcv/FAKE")
        assert resp.status_code == 200
        assert resp.json() == []
