"""
Token unlock scraper untuk token.unlocks.app data.

Tracks upcoming token unlock events yang bisa impact price.
"""

from __future__ import annotations
import json
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from redis.asyncio import Redis

from autohedge_risk_intelligence.config import settings
from autohedge_risk_intelligence.logging_config import get_logger
from autohedge_risk_intelligence.models import TokenUnlock
from autohedge_risk_intelligence.scrapers.base import BaseScraper

logger = get_logger(__name__)


class TokenUnlockScraper(BaseScraper):
    """
    Scraper untuk token unlock events.

    Token unlocks can create significant selling pressure
    when large amounts become available to the market.
    """

    def __init__(
        self,
        redis_client: Redis | None = None,
        api_base: str | None = None,
    ) -> None:
        """Initialize token unlock scraper."""
        super().__init__(redis_client)
        self.api_base = api_base or settings.token_unlocks_api_base

    async def fetch_upcoming_unlocks(
        self,
        days_ahead: int = 30,
        min_value_usd: float = 1_000_000,  # $1M minimum
    ) -> list[TokenUnlock]:
        """
        Fetch upcoming token unlocks.

        Args:
            days_ahead: Days to look ahead
            min_value_usd: Minimum unlock value in USD

        Returns:
            List of TokenUnlock events
        """
        cache_key = self._make_cache_key("upcoming", str(days_ahead), str(min_value_usd))
        cached = await self._get_cached(cache_key)
        if cached:
            return [TokenUnlock(**item) for item in json.loads(cached)]

        try:
            # Token Unlocks API
            url = f"{self.api_base}/v1/unlocks"
            params = {
                "limit": 100,
                "sortBy": "amount",
                "order": "desc",
            }

            response = await self._fetch_with_retry(url, params=params)
            data = response.json()

            result = []
            cutoff_date = datetime.now(timezone.utc) + timedelta(days=days_ahead)

            for item in data.get("data", []):
                unlock_date_str = item.get("unlockDate")
                if not unlock_date_str:
                    continue

                try:
                    unlock_date = datetime.fromisoformat(unlock_date_str.replace("Z", "+00:00"))

                    # Skip if past or beyond cutoff
                    if unlock_date < datetime.now(timezone.utc):
                        continue
                    if unlock_date > cutoff_date:
                        continue

                    amount_usd = float(item.get("amountUsd", 0))
                    if amount_usd < min_value_usd:
                        continue

                    unlock = TokenUnlock(
                        symbol=item.get("symbol", ""),
                        amount=float(item.get("amount", 0)),
                        amount_usd=amount_usd,
                        unlock_date=unlock_date,
                        percentage_of_supply=float(item.get("percentOfSupply", 0)),
                    )
                    result.append(unlock)

                except (ValueError, KeyError, TypeError) as e:
                    logger.warning(
                        "unlock_parse_failed",
                        item=item.get("symbol"),
                        error=str(e),
                    )
                    continue

            # Cache dengan 1 hour TTL
            await self._set_cached(
                cache_key,
                json.dumps([item.model_dump(mode="json") for item in result]),
                ttl=3600,
            )

            logger.info(
                "token_unlocks_fetched",
                count=len(result),
                days_ahead=days_ahead,
            )

            return result

        except Exception as e:
            logger.error(
                "token_unlocks_fetch_failed",
                error=str(e),
                error_type=type(e).__name__,
            )
            return []

    async def fetch(self, days_ahead: int = 30) -> list[TokenUnlock]:
        """Fetch token unlocks (alias for compatibility)."""
        return await self.fetch_upcoming_unlocks(days_ahead=days_ahead)

    async def get_large_unlocks(
        self,
        threshold_pct: float = 5.0,  # 5% of supply
        days_ahead: int = 30,
    ) -> list[TokenUnlock]:
        """
        Get unlocks that are significant percentage of supply.

        Args:
            threshold_pct: Minimum percentage of supply
            days_ahead: Days to look ahead

        Returns:
            List of significant TokenUnlock events
        """
        all_unlocks = await self.fetch_upcoming_unlocks(days_ahead=days_ahead, min_value_usd=0)

        return [u for u in all_unlocks if u.percentage_of_supply >= threshold_pct]
