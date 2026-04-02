"""
Risk Scoring Service - Core hedge coefficient calculation.

Hedge Coefficient Formula:
H = Σ(P_event * V_position * σ_market)

Where:
- P_event = Probability of risk event occurring
- V_position = Position value in USD
- σ_market = Volatility factor (expected impact)
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from autohedge_risk_intelligence.models import (
    EventClassification,
    EventCategory,
    Position,
    RiskLevel,
    RiskScore,
)


class RiskScoringService:
    """
    Service untuk menghitung risk scores dan hedge coefficients.

    Hedge coefficient adalah nilai yang menunjukkan seberapa besar
    posisi harus di-hedge untuk melindungi dari risiko.
    """

    # Default volatility factors berdasarkan event category
    DEFAULT_VOLATILITY_FACTORS: dict[EventCategory, float] = {
        EventCategory.MACRO: 0.15,  # Macro events: 15% expected impact
        EventCategory.ON_CHAIN: 0.10,  # On-chain events: 10% expected impact
        EventCategory.SENTIMENT: 0.08,  # Sentiment events: 8% expected impact
        EventCategory.UNLOCK: 0.12,  # Token unlocks: 12% expected impact
        EventCategory.WHALE: 0.09,  # Whale movements: 9% expected impact
    }

    # Risk level multipliers
    RISK_LEVEL_MULTIPLIERS: dict[RiskLevel, float] = {
        RiskLevel.LOW: 0.5,
        RiskLevel.MEDIUM: 1.0,
        RiskLevel.HIGH: 1.5,
        RiskLevel.CRITICAL: 2.0,
    }
    }

    def __init__(
        self,
        custom_volatility_factors: dict[EventCategory, float] | None = None,
    ) -> None:
        """Initialize risk scoring service."""
        self.volatility_factors = (
            custom_volatility_factors or self.DEFAULT_VOLATILITY_FACTORS
        )

    def calculate_hedge_coefficient(
        self,
        position_value: float,
        events: list[EventClassification],
    ) -> float:
        """
        Calculate hedge coefficient menggunakan formula:
        H = Σ(P_event * V_position * σ_market * risk_multiplier)

        Args:
            position_value: Position value in USD
            events: List of relevant events

        Returns:
            Hedge coefficient (0-1, where 1 means full hedge)
        """
        if not events:
            return 0.0

        if position_value <= 0:
            return 0.0

        hedge_components = []

        for event in events:
            # Get volatility factor untuk category
            sigma = self.volatility_factors.get(
                event.category,
                self.DEFAULT_VOLATILITY_FACTORS[EventCategory.MACRO],
            )

            # Apply risk level multiplier
            risk_multiplier = self.RISK_LEVEL_MULTIPLIERS.get(
                event.risk_level, 1.0
            )

            # Calculate component
            component = (
                event.probability
                * position_value
                * sigma
                * risk_multiplier
                * event.confidence
            )

            hedge_components.append(component)

        # Sum semua components dan divide oleh position value
        total_hedge_value = sum(hedge_components)

        # Normalize: hedge coefficient harus antara 0-1
        hedge_coefficient = min(total_hedge_value / position_value, 1.0)

        return round(hedge_coefficient, 4)

    def calculate_risk_score(
        self,
        events: list[EventClassification],
    ) -> float:
        """
        Calculate overall risk score (0-100).

        Args:
            events: List of relevant events

        Returns:
            Risk score dari 0 (no risk) sampai 100 (maximum risk)
        """
        if not events:
            return 0.0

        # Weight risk score oleh probability dan confidence
        weighted_scores = []

        for event in events:
            # Base score dari risk level
            base_score = {
                RiskLevel.LOW: 25,
                RiskLevel.MEDIUM: 50,
                RiskLevel.HIGH: 75,
                RiskLevel.CRITICAL: 100,
            }[event.risk_level]

            # Weight oleh probability dan confidence
            weighted_score = base_score * event.probability * event.confidence

            weighted_scores.append(weighted_score)

        # Average dan cap di 100
        avg_score = sum(weighted_scores) / len(weighted_scores) if weighted_scores else 0.0

        return round(min(avg_score, 100.0), 2)

    def calculate_max_drawdown_risk(
        self,
        events: list[EventClassification],
        leverage: float = 1.0,
    ) -> float:
        """
        Estimate maximum drawdown risk (0-1).

        Args:
            events: List of relevant events
            leverage: Position leverage multiplier

        Returns:
            Estimated max drawdown (0-1)
        """
        if not events:
            return 0.0

        # Find event dengan highest expected impact
        max_impact = 0.0

        for event in events:
            sigma = self.volatility_factors.get(
                event.category,
                self.DEFAULT_VOLATILITY_FACTORS[EventCategory.MACRO],
            )

            risk_multiplier = self.RISK_LEVEL_MULTIPLIERS.get(
                event.risk_level, 1.0
            )

            # Expected impact = probability * volatility * risk_multiplier
            expected_impact = event.probability * sigma * risk_multiplier

            max_impact = max(max_impact, expected_impact)

        # Apply leverage effect
        drawdown_risk = min(max_impact * leverage, 1.0)

        return round(drawdown_risk, 4)

    def score_position(
        self,
        position: Position,
        events: list[EventClassification],
        hedge_budget_pct: float = 0.02,
    ) -> RiskScore:
        """
        Calculate complete risk score untuk position.

        Args:
            position: Position data
            events: List of relevant events
            hedge_budget_pct: Maximum percentage of position value untuk hedge (default 2%)

        Returns:
            Complete RiskScore

        Raises:
            ValueError: If hedge_budget_pct is not in valid range
        """
        if not 0 < hedge_budget_pct <= 1:
            raise ValueError("hedge_budget_pct must be between 0 and 1")

        position_value = abs(position.size * position.entry_price)

        hedge_coefficient = self.calculate_hedge_coefficient(
            position_value, events
        )

        risk_score = self.calculate_risk_score(events)

        max_drawdown_risk = self.calculate_max_drawdown_risk(
            events, position.leverage
        )

        # Recommended hedge amount = min(calculated, budget limit)
        max_hedge_amount = position_value * hedge_budget_pct
        recommended_hedge = min(
            position_value * hedge_coefficient,
            max_hedge_amount,
        )

        return RiskScore(
            position_value=position_value,
            events=events,
            hedge_coefficient=hedge_coefficient,
            risk_score=risk_score,
            recommended_hedge_amount=round(recommended_hedge, 2),
            max_drawdown_risk=max_drawdown_risk,
            calculated_at=datetime.now(timezone.utc),
        )

    def filter_relevant_events(
        self,
        events: list[EventClassification],
        min_probability: float = 0.3,
        min_confidence: float = 0.5,
        min_risk_level: RiskLevel = RiskLevel.MEDIUM,
    ) -> list[EventClassification]:
        """
        Filter events hanya yang relevant untuk hedge decision.

        Args:
            events: All events
            min_probability: Minimum probability threshold
            min_confidence: Minimum confidence threshold
            min_risk_level: Minimum risk level

        Returns:
            Filtered events
        """
        risk_order = {
            RiskLevel.LOW: 0,
            RiskLevel.MEDIUM: 1,
            RiskLevel.HIGH: 2,
            RiskLevel.CRITICAL: 3,
        }

        filtered = [
            event
            for event in events
            if (
                event.probability >= min_probability
                and event.confidence >= min_confidence
                and risk_order[event.risk_level] >= risk_order[min_risk_level]
                and event.is_active
            )
        ]

        return sorted(
            filtered,
            key=lambda e: (e.probability * e.confidence),
            reverse=True,
        )

    def get_event_summary(
        self,
        events: list[EventClassification],
    ) -> dict[str, Any]:
        """
        Get summary statistics dari events.

        Args:
            events: List of events

        Returns:
            Summary statistics
        """
        if not events:
            return {
                "total": 0,
                "by_risk_level": {},
                "by_category": {},
                "avg_probability": 0.0,
                "avg_confidence": 0.0,
            }

        by_risk_level = {level.value: 0 for level in RiskLevel}
        by_category = {cat.value: 0 for cat in EventCategory}

        for event in events:
            by_risk_level[event.risk_level.value] += 1
            by_category[event.category.value] += 1

        return {
            "total": len(events),
            "by_risk_level": by_risk_level,
            "by_category": by_category,
            "avg_probability": round(
                sum(e.probability for e in events) / len(events), 4
            ),
            "avg_confidence": round(
                sum(e.confidence for e in events) / len(events), 4
            ),
        }
