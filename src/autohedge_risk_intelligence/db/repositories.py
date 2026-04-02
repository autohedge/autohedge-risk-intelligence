"""
Repository pattern untuk database operations.

Menyediakan clean abstraction layer untuk database access.
"""

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from autohedge_risk_intelligence.db.base import async_session_maker
from autohedge_risk_intelligence.db.models import EventModel, PositionModel, RiskScoreHistory
from autohedge_risk_intelligence.logging_config import get_logger

logger = get_logger(__name__)


class EventRepository:
    """Repository untuk event operations."""

    def __init__(self, session: AsyncSession | None = None) -> None:
        self._session = session
        self._logger = logger.bind(repository="EventRepository")

    async def _get_session(self) -> AsyncSession:
        if self._session:
            return self._session
        return async_session_maker()

    async def create(
        self,
        event_id: str,
        category: str,
        title: str,
        description: str,
        risk_level: str,
        probability: float,
        confidence: float,
        volatility_factor: float,
        metadata: dict[str, Any] | None = None,
        source: str = "system",
    ) -> EventModel:
        """Create new event."""
        session = await self._get_session()

        event = EventModel(
            id=event_id,
            category=category,
            title=title,
            description=description,
            risk_level=risk_level,
            probability=probability,
            confidence=confidence,
            volatility_factor=volatility_factor,
            metadata=metadata or {},
            source=source,
            timestamp=datetime.now(timezone.utc),
        )

        session.add(event)
        await session.commit()
        await session.refresh(event)

        self._logger.info(
            "event_created",
            event_id=event_id,
            category=category,
            risk_level=risk_level,
        )

        return event

    async def get(self, event_id: str) -> EventModel | None:
        """Get event by ID."""
        session = await self._get_session()

        result = await session.execute(select(EventModel).where(EventModel.id == event_id))
        return result.scalars().first()

    async def list_active(
        self,
        min_risk_level: str | None = None,
        limit: int = 100,
    ) -> list[EventModel]:
        """List active events."""
        from sqlalchemy import case

        session = await self._get_session()

        query = select(EventModel).where(EventModel.is_active == True)

        if min_risk_level:
            risk_order = {"low": 1, "medium": 2, "high": 3, "critical": 4}
            min_order = risk_order.get(min_risk_level.lower(), 0)

            # Create CASE expression untuk risk level ordering
            risk_case = case(
                *(
                    (EventModel.risk_level == level, order)
                    for level, order in risk_order.items()
                ),
                else_=0,
            )

            query = query.where(risk_case >= min_order)

        query = query.order_by(EventModel.timestamp.desc()).limit(limit)

        result = await session.execute(query)
        return list(result.scalars().all())

    async def deactivate(self, event_id: str) -> bool:
        """Deactivate event."""
        session = await self._get_session()

        result = await session.execute(
            update(EventModel)
            .where(EventModel.id == event_id)
            .values(is_active=False, updated_at=datetime.now(timezone.utc))
        )

        await session.commit()

        success = result.rowcount > 0
        if success:
            self._logger.info("event_deactivated", event_id=event_id)

        return success


class PositionRepository:
    """Repository untuk position operations."""

    def __init__(self, session: AsyncSession | None = None) -> None:
        self._session = session
        self._logger = logger.bind(repository="PositionRepository")

    async def _get_session(self) -> AsyncSession:
        if self._session:
            return self._session
        return async_session_maker()

    async def upsert(
        self,
        wallet_address: str,
        exchange: str,
        symbol: str,
        side: str,
        size: float,
        entry_price: float,
        current_price: float,
        leverage: float,
        liquidation_price: float,
        unrealized_pnl: float = 0.0,
    ) -> PositionModel:
        """Create or update position."""
        session = await self._get_session()

        # Check if position exists
        result = await session.execute(
            select(PositionModel).where(
                PositionModel.wallet_address == wallet_address,
                PositionModel.exchange == exchange,
                PositionModel.symbol == symbol,
            )
        )
        position = result.scalars().first()

        if position:
            # Update existing
            position.side = side
            position.size = size
            position.entry_price = entry_price
            position.current_price = current_price
            position.leverage = leverage
            position.liquidation_price = liquidation_price
            position.unrealized_pnl = unrealized_pnl
        else:
            # Create new
            position = PositionModel(
                id=uuid4(),
                wallet_address=wallet_address,
                exchange=exchange,
                symbol=symbol,
                side=side,
                size=size,
                entry_price=entry_price,
                current_price=current_price,
                leverage=leverage,
                liquidation_price=liquidation_price,
                unrealized_pnl=unrealized_pnl,
            )
            session.add(position)

        await session.commit()
        await session.refresh(position)

        self._logger.info(
            "position_upserted",
            position_id=position.id,
            wallet=wallet_address,
            symbol=symbol,
        )

        return position

    async def get_by_wallet(self, wallet_address: str) -> list[PositionModel]:
        """Get all positions for wallet."""
        session = await self._get_session()

        result = await session.execute(
            select(PositionModel).where(PositionModel.wallet_address == wallet_address)
        )
        return list(result.scalars().all())

    async def update_risk_score(
        self,
        position_id: UUID,
        risk_score: float,
        hedge_coefficient: float,
    ) -> bool:
        """Update position risk score."""
        session = await self._get_session()

        result = await session.execute(
            update(PositionModel)
            .where(PositionModel.id == position_id)
            .values(
                current_risk_score=risk_score,
                current_hedge_coefficient=hedge_coefficient,
                last_hedged_at=datetime.now(timezone.utc),
            )
        )

        await session.commit()
        return result.rowcount > 0
