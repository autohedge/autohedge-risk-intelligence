"""
Data models untuk Risk Intelligence Engine.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class RiskLevel(str, Enum):
    """Risk classification levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class EventCategory(str, Enum):
    """Event categories."""

    MACRO = "macro"
    ON_CHAIN = "on_chain"
    SENTIMENT = "sentiment"
    UNLOCK = "unlock"
    WHALE = "whale"


class EventClassification(BaseModel):
    """Classification untuk market event."""

    event_id: str = Field(..., description="Unique event identifier")
    category: EventCategory = Field(..., description="Event category")
    title: str = Field(..., description="Event title")
    description: str = Field(..., description="Event description")
    risk_level: RiskLevel = Field(..., description="Risk level classification")
    probability: float = Field(
        ..., ge=0.0, le=1.0, description="Probability of event occurring (0-1)"
    )
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Model confidence score (0-1)"
    )
    volatility_factor: float = Field(
        ..., ge=0.0, description="Expected volatility impact factor"
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Event timestamp"
    )
    expiry: datetime | None = Field(None, description="Event expiry time")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    is_active: bool = Field(default=True, description="Whether this event is still active")

    @field_validator("probability")
    @classmethod
    def validate_probability(cls, v: float) -> float:
        """Validate probability is in valid range."""
        if not 0.0 <= v <= 1.0:
            raise ValueError("Probability must be between 0 and 1")
        return round(v, 4)


class Event(BaseModel):
    """Market event dengan risk intelligence data."""

    id: str = Field(..., description="Unique event identifier")
    classification: EventClassification = Field(..., description="Event classification")
    source: str = Field(..., description="Data source")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = Field(default=True)


class RiskScore(BaseModel):
    """Risk score untuk sebuah position."""

    position_value: float = Field(..., gt=0, description="Position value in USD")
    events: list[EventClassification] = Field(
        default_factory=list, description="Relevant events"
    )
    hedge_coefficient: float = Field(..., ge=0.0, description="Calculated hedge coefficient")
    risk_score: float = Field(..., ge=0.0, le=100.0, description="Overall risk score (0-100)")
    recommended_hedge_amount: float = Field(
        ..., ge=0.0, description="Recommended hedge amount in USD"
    )
    max_drawdown_risk: float = Field(
        ..., ge=0.0, le=1.0, description="Maximum drawdown risk (0-1)"
    )
    calculated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class MacroData(BaseModel):
    """Macro economic data."""

    indicator: str = Field(..., description="Economic indicator name")
    value: float = Field(..., description="Indicator value")
    previous_value: float | None = Field(None, description="Previous value")
    timestamp: datetime = Field(..., description="Data timestamp")
    source: str = Field(..., description="Data source")


class WhaleMovement(BaseModel):
    """Whale movement data."""

    transaction_hash: str = Field(..., description="Transaction hash")
    symbol: str = Field(..., description="Token symbol")
    amount: float = Field(..., gt=0, description="Amount transferred")
    amount_usd: float = Field(..., gt=0, description="Amount in USD")
    from_address: str = Field(..., description="From address")
    to_address: str = Field(..., description="To address")
    exchange: str | None = Field(None, description="Exchange name if applicable")
    timestamp: datetime = Field(..., description="Transaction timestamp")


class TokenUnlock(BaseModel):
    """Token unlock event data."""

    symbol: str = Field(..., description="Token symbol")
    amount: float = Field(..., gt=0, description="Amount to unlock")
    amount_usd: float = Field(..., gt=0, description="Amount in USD")
    unlock_date: datetime = Field(..., description="Unlock date")
    percentage_of_supply: float = Field(
        ..., ge=0.0, le=100.0, description="Percentage of total supply"
    )


class SentimentData(BaseModel):
    """Sentiment analysis data."""

    source: str = Field(..., description="Sentiment source (twitter, discord, news)")
    content: str = Field(..., description="Content text")
    sentiment_score: float = Field(
        ..., ge=-1.0, le=1.0, description="Sentiment score (-1 to 1)"
    )
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict[str, Any] = Field(default_factory=dict)


class Position(BaseModel):
    """Position data dari Perp DEX."""

    exchange: str = Field(..., description="Exchange name (hyperliquid, dydx, gmx)")
    symbol: str = Field(..., description="Trading pair symbol")
    side: str = Field(..., pattern="^(long|short)$", description="Position side")
    size: float = Field(..., description="Position size")
    entry_price: float = Field(..., gt=0, description="Entry price")
    current_price: float = Field(..., gt=0, description="Current price")
    leverage: float = Field(..., ge=1.0, description="Leverage multiplier")
    liquidation_price: float = Field(..., gt=0, description="Liquidation price")
    unrealized_pnl: float = Field(..., description="Unrealized PnL")
    wallet_address: str = Field(..., description="Wallet address")


__all__ = [
    "RiskLevel",
    "EventCategory",
    "EventClassification",
    "Event",
    "RiskScore",
    "MacroData",
    "WhaleMovement",
    "TokenUnlock",
    "SentimentData",
    "Position",
]
