"""
Unit tests untuk RiskScoringService.
"""

from datetime import datetime

import pytest

from autohedge_risk_intelligence.models import (
    EventCategory,
    EventClassification,
    Position,
    RiskLevel,
)
from autohedge_risk_intelligence.services.risk_scoring import RiskScoringService


@pytest.fixture
def risk_service():
    """Create risk scoring service fixture."""
    return RiskScoringService()


@pytest.fixture
def sample_position():
    """Create sample position fixture."""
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
    """Create sample events fixture."""
    return [
        EventClassification(
            event_id="evt_1",
            category=EventCategory.MACRO,
            title="Fed Rate Hike Expected",
            description="Fed is expected to raise rates by 25bps",
            risk_level=RiskLevel.HIGH,
            probability=0.75,
            confidence=0.85,
            volatility_factor=0.15,
            timestamp=datetime.utcnow(),
        ),
        EventClassification(
            event_id="evt_2",
            category=EventCategory.WHALE,
            title="Large BTC Transfer to Exchange",
            description="5000 BTC moved to Binance",
            risk_level=RiskLevel.MEDIUM,
            probability=0.60,
            confidence=0.70,
            volatility_factor=0.09,
            timestamp=datetime.utcnow(),
        ),
    ]


class TestRiskScoringService:
    """Test suite untuk RiskScoringService."""

    def test_calculate_hedge_coefficient_with_events(self, risk_service, sample_position, sample_events):
        """Test hedge coefficient calculation dengan events."""
        position_value = sample_position.size * sample_position.entry_price  # 65000

        hedge_coeff = risk_service.calculate_hedge_coefficient(position_value, sample_events)

        assert 0.0 <= hedge_coeff <= 1.0
        assert hedge_coeff > 0.0  # Should be positive with events

    def test_calculate_hedge_coefficient_without_events(self, risk_service, sample_position):
        """Test hedge coefficient calculation tanpa events."""
        position_value = sample_position.size * sample_position.entry_price

        hedge_coeff = risk_service.calculate_hedge_coefficient(position_value, [])

        assert hedge_coeff == 0.0

    def test_calculate_risk_score(self, risk_service, sample_events):
        """Test risk score calculation."""
        risk_score = risk_service.calculate_risk_score(sample_events)

        assert 0.0 <= risk_score <= 100.0
        assert risk_score > 0.0

    def test_calculate_max_drawdown_risk(self, risk_service, sample_events, sample_position):
        """Test max drawdown risk calculation."""
        drawdown_risk = risk_service.calculate_max_drawdown_risk(
            sample_events,
            sample_position.leverage,
        )

        assert 0.0 <= drawdown_risk <= 1.0

    def test_score_position(self, risk_service, sample_position, sample_events):
        """Test complete position scoring."""
        risk_score = risk_service.score_position(
            sample_position,
            sample_events,
            hedge_budget_pct=0.02,
        )

        assert risk_score.position_value == 65000.0
        assert 0.0 <= risk_score.hedge_coefficient <= 1.0
        assert 0.0 <= risk_score.risk_score <= 100.0
        assert risk_score.recommended_hedge_amount >= 0.0
        assert 0.0 <= risk_score.max_drawdown_risk <= 1.0

    def test_filter_relevant_events(self, risk_service, sample_events):
        """Test event filtering."""
        # Add low-risk event
        all_events = sample_events + [
            EventClassification(
                event_id="evt_3",
                category=EventCategory.SENTIMENT,
                title="Minor sentiment change",
                description="Minor social sentiment change",
                risk_level=RiskLevel.LOW,
                probability=0.2,
                confidence=0.6,
                volatility_factor=0.05,
                timestamp=datetime.utcnow(),
            ),
        ]

        filtered = risk_service.filter_relevant_events(
            all_events,
            min_probability=0.3,
            min_risk_level=RiskLevel.MEDIUM,
        )

        # Should only return the 2 original events
        assert len(filtered) == 2

    def test_get_event_summary(self, risk_service, sample_events):
        """Test event summary."""
        summary = risk_service.get_event_summary(sample_events)

        assert summary["total"] == 2
        assert summary["avg_probability"] > 0.0
        assert summary["avg_confidence"] > 0.0
        assert summary["by_risk_level"]["high"] == 1
        assert summary["by_risk_level"]["medium"] == 1

    def test_custom_volatility_factors(self, sample_position, sample_events):
        """Test dengan custom volatility factors."""
        custom_factors = {
            EventCategory.MACRO: 0.20,
            EventCategory.WHALE: 0.15,
        }

        service = RiskScoringService(custom_volatility_factors=custom_factors)

        position_value = sample_position.size * sample_position.entry_price
        hedge_coeff = service.calculate_hedge_coefficient(position_value, sample_events)

        # Should be higher dengan custom factors
        assert hedge_coeff > 0.0
