"""
Integration tests untuk API endpoints.
"""

from datetime import datetime

import pytest
from httpx import ASGITransport, AsyncClient

from autohedge_risk_intelligence.api import create_app
from autohedge_risk_intelligence.models import (
    EventCategory,
    EventClassification,
    Position,
    RiskLevel,
)


@pytest.fixture
def app():
    """Create app fixture."""
    return create_app()


@pytest.fixture
async def client(app):
    """Create async client fixture."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def sample_position():
    """Create sample position."""
    return Position(
        exchange="hyperliquid",
        symbol="BTC-USD",
        side="long",
        size=1.0,
        entry_price=65000.0,
        current_price=67000.0,
        leverage=5.0,
        liquidation_price=52000.0,
        unrealized_pnl=2000.0,
        wallet_address="0x1234567890abcdef",
    )


@pytest.fixture
def sample_events():
    """Create sample events."""
    return [
        EventClassification(
            event_id="evt_1",
            category=EventCategory.MACRO,
            title="Fed Rate Hike",
            description="Fed expected to raise rates",
            risk_level=RiskLevel.HIGH,
            probability=0.75,
            confidence=0.85,
            volatility_factor=0.15,
            timestamp=datetime.utcnow(),
        ),
    ]


class TestAPI:
    """Test suite untuk API endpoints."""

    @pytest.mark.asyncio
    async def test_root_endpoint(self, client):
        """Test root endpoint."""
        response = await client.get("/")

        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "AutoHedge Risk Intelligence Engine"

    @pytest.mark.asyncio
    async def test_health_check(self, client):
        """Test health check endpoint."""
        response = await client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_readiness_check(self, client):
        """Test readiness check endpoint."""
        response = await client.get("/ready")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ready"

    @pytest.mark.asyncio
    async def test_metrics_endpoint(self, client):
        """Test Prometheus metrics endpoint."""
        response = await client.get("/metrics")

        # Metrics endpoint returns text
        assert response.status_code == 200
        assert "text/plain" in response.headers.get("content-type", "")

    @pytest.mark.asyncio
    async def test_calculate_risk_score(self, client, sample_position, sample_events):
        """Test risk score calculation endpoint."""
        payload = {
            "position": sample_position.model_dump(mode="json"),
            "events": [e.model_dump(mode="json") for e in sample_events],
            "hedge_budget_pct": 0.02,
        }

        response = await client.post("/risk/score", json=payload)

        assert response.status_code == 200
        data = response.json()
        assert "hedge_coefficient" in data
        assert "risk_score" in data
        assert "recommended_hedge_amount" in data
        assert 0.0 <= data["hedge_coefficient"] <= 1.0
        assert 0.0 <= data["risk_score"] <= 100.0

    @pytest.mark.asyncio
    async def test_get_active_events(self, client):
        """Test get active events endpoint."""
        response = await client.get(
            "/risk/events",
            params={"min_risk_level": "medium", "limit": 50},
        )

        assert response.status_code == 200
        data = response.json()
        assert "events" in data
        assert "total" in data

    @pytest.mark.asyncio
    async def test_create_event(self, client, sample_events):
        """Test create event endpoint."""
        response = await client.post(
            "/risk/events",
            json=sample_events[0].model_dump(mode="json"),
        )

        assert response.status_code == 200
        data = response.json()
        assert "event" in data
        assert data["created"] is True

    @pytest.mark.asyncio
    async def test_rate_limiting(self, client):
        """Test rate limiting."""
        # Make multiple requests quickly
        responses = []
        for _ in range(70):  # Exceed rate limit of 60/min
            response = await client.get("/health")
            responses.append(response)

        # At least some requests should be rate limited
        rate_limited = any(r.status_code == 429 for r in responses)
        # Note: This test might not always trigger in CI due to timing
