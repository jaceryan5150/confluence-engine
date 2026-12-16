import pytest
from httpx import ASGITransport, AsyncClient

from confluence_engine.api.app import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.live
async def test_range_endpoint(client):
    resp = await client.get("/api/range/TSLA")
    assert resp.status_code == 200
    data = resp.json()
    assert "range_score" in data
    assert "suggested_structure" in data
    assert data["range_high"] > data["range_low"]


@pytest.mark.live
async def test_structure_endpoint(client):
    resp = await client.get("/api/range/TSLA/structure?type=iron_condor&dte=30")
    assert resp.status_code == 200
    data = resp.json()
    assert data["structure"] == "iron_condor"
    assert len(data["legs"]) == 4
    assert len(data["payoff_curve"]) > 0


@pytest.mark.live
async def test_structure_with_overrides(client):
    resp = await client.get('/api/range/TSLA/structure?type=iron_condor&dte=30&overrides={"range_high":400}')
    assert resp.status_code == 200


@pytest.mark.live
async def test_invalid_structure_type(client):
    resp = await client.get("/api/range/TSLA/structure?type=straddle")
    assert resp.status_code == 400
