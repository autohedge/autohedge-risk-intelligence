"""
SQLAlchemy models untuk persistent storage.
"""

from datetime import datetime, timezone
from typing import Any
from uuid import UUID as PyUUID

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from autohedge_risk_intelligence.db.base import Base


class TimestampMixin:
    """Mixin untuk created_at dan updated_at timestamps."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class EventModel(Base, TimestampMixin):
    """
    Database model untuk market events.

    Menyimpan:
    - Event classifications
    - Risk scores
    - Metadata
    """

    __tablename__ = "events"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    probability: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    volatility_factor: Mapped[float] = mapped_column(Float, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expiry: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=True, default=dict)
    source: Mapped[str] = mapped_column(String(100), nullable=False, default="system")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)

    def __repr__(self) -> str:
        return f"<EventModel(id={self.id}, title={self.title}, risk_level={self.risk_level})>"


class PositionModel(Base, TimestampMixin):
    """
    Database model untuk tracked positions.

    Menyimpan:
    - Position data dari DEX
    - Risk scores history
    - Hedge recommendations
    """

    __tablename__ = "positions"

    id: Mapped[PyUUID] = mapped_column(UUID, primary_key=True, default=lambda: PyUUID(bytes=bytes(bytearray(16))))
    wallet_address: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    exchange: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False)
    side: Mapped[str] = mapped_column(String(10), nullable=False)
    size: Mapped[float] = mapped_column(Float, nullable=False)
    entry_price: Mapped[float] = mapped_column(Float, nullable=False)
    current_price: Mapped[float] = mapped_column(Float, nullable=False)
    leverage: Mapped[float] = mapped_column(Float, nullable=False)
    liquidation_price: Mapped[float] = mapped_column(Float, nullable=False)
    unrealized_pnl: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # Risk tracking
    current_risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    current_hedge_coefficient: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_hedged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:
        return f"<PositionModel(id={self.id}, wallet={self.wallet_address}, symbol={self.symbol})>"


class RiskScoreHistory(Base, TimestampMixin):
    """
    Database model untuk risk score history.

    Menyimpan:
    - Historical risk scores
    - Hedge recommendations
    - Event context
    """

    __tablename__ = "risk_score_history"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    position_id: Mapped[PyUUID] = mapped_column(
        UUID, ForeignKey("positions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position_value: Mapped[float] = mapped_column(Float, nullable=False)
    hedge_coefficient: Mapped[float] = mapped_column(Float, nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    recommended_hedge_amount: Mapped[float] = mapped_column(Float, nullable=False)
    max_drawdown_risk: Mapped[float] = mapped_column(Float, nullable=False)
    events_at_time: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=True, default=list)
    was_hedged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Relationship
    position: Mapped["PositionModel"] = relationship(
        "PositionModel", backref="risk_history"
    )

    def __repr__(self) -> str:
        return f"<RiskScoreHistory(id={self.id}, risk_score={self.risk_score})>"
