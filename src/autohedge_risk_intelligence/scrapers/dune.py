"""
Dune Analytics scraper untuk on-chain data queries.

Dune provides SQL access to on-chain data from multiple blockchains.
"""

from __future__ import annotations
import json
from datetime import datetime, timezone
from typing import Any

from redis.asyncio import Redis

from autohedge_risk_intelligence.config import settings
from autohedge_risk_intelligence.logging_config import get_logger
from autohedge_risk_intelligence.scrapers.base import BaseScraper

logger = get_logger(__name__)


class DuneAnalyticsScraper(BaseScraper):
    """
    Scraper untuk Dune Analytics queries.

    Can query:
    - Exchange inflows/outflows
    - Whale movements
    - Open interest data
    - Funding rates
    """

    # Common query templates
    QUERY_EXCHANGE_OUTFLOWS = """
    SELECT
        date_trunc('day', time) as day,
        token_symbol,
        sum(amount_usd) as total_outflow_usd,
        count(*) as transaction_count
    FROM dex.trades
    WHERE time > NOW() - INTERVAL '7 days'
        AND token_to = '{address}'
    GROUP BY 1, 2
    ORDER BY 1 DESC, 3 DESC
    """

    def __init__(
        self,
        redis_client: Redis | None = None,
        api_key: str | None = None,
    ) -> None:
        """Initialize Dune scraper."""
        super().__init__(redis_client)
        self.api_key = api_key or settings.dune_api_key

    async def execute_query(
        self,
        query_id: int,
        parameters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Execute a Dune query by ID.

        Args:
            query_id: Dune query ID
            parameters: Query parameters

        Returns:
            Query results
        """
        if not self.api_key:
            raise ValueError("Dune API key is required")

        cache_key = self._make_cache_key("query", str(query_id), str(parameters or {}))
        cached = await self._get_cached(cache_key)
        if cached:
            return json.loads(cached)

        url = f"{settings.dune_base_url}/query/{query_id}/execute"

        headers = {
            "x-dune-api-key": self.api_key,
        }

        body = {}
        if parameters:
            body["parameters"] = parameters

        try:
            response = await self._fetch_with_retry(
                url,
                method="POST",
                headers=headers,
                json=body,
            )

            data = response.json()
            result = data.get("result", {}).get("rows", [])

            # Cache dengan 5 min TTL
            await self._set_cached(
                cache_key,
                json.dumps(result),
                ttl=300,
            )

            return result

        except Exception as e:
            logger.error(
                "dune_query_failed",
                query_id=query_id,
                error=str(e),
                error_type=type(e).__name__,
            )
            return []

    async def get_latest_result(
        self,
        query_id: int,
    ) -> dict[str, Any] | None:
        """
        Get latest result from a Dune query without re-executing.

        Args:
            query_id: Dune query ID

        Returns:
            Query result or None
        """
        if not self.api_key:
            raise ValueError("Dune API key is required")

        url = f"{settings.dune_base_url}/query/{query_id}/results"

        headers = {
            "x-dune-api-key": self.api_key,
        }

        try:
            response = await self._fetch_with_retry(url, headers=headers)
            data = response.json()
            return data.get("result")
        except Exception as e:
            logger.warning(
                "dune_latest_result_failed",
                query_id=query_id,
                error=str(e),
            )
            return None

    async def fetch_btc_outflows(
        self,
        days: int = 7,
    ) -> list[dict[str, Any]]:
        """
        Fetch BTC outflows from exchanges.

        Args:
            days: Number of days to look back

        Returns:
            List of outflow data
        """
        # This would use a pre-configured query ID
        # For now, return placeholder
        return []

    async def fetch(self, query_id: int = None) -> list[dict[str, Any]]:
        """Fetch Dune query results (alias for compatibility)."""
        if query_id is None:
            return []
        return await self.execute_query(query_id)
