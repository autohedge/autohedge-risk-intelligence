"""
Whale movement scraper menggunakan Whale Alert API.
"""

from __future__ import annotations
from datetime import datetime, timedelta
from typing import Any

from redis.asyncio import Redis

from autohedge_risk_intelligence.config import settings
from autohedge_risk_intelligence.logging_config import get_logger
from autohedge_risk_intelligence.models import WhaleMovement
from autohedge_risk_intelligence.scrapers.base import BaseScraper


class WhaleAlertScraper(BaseScraper):
    """
    Scraper untuk whale movements dari Whale Alert API.

    Whale Alert tracks large cryptocurrency transactions
    and provides real-time alerts for significant movements.
    """

    API_BASE_URL = "https://api.whale-alert.io/v1"
    MIN_VALUE_USD = 500000  # Minimum $500k transactions

    def __init__(
        self,
        redis_client: Redis | None = None,
        api_key: str | None = None,
    ) -> None:
        """Initialize whale alert scraper."""
        super().__init__(redis_client)
        self.api_key = api_key or settings.whale_alert_api_key

    async def fetch_transactions(
        self,
        min_value: int = MIN_VALUE_USD,
        limit: int = 100,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> list[WhaleMovement]:
        """
        Fetch whale transactions dari Whale Alert API.

        Args:
            min_value: Minimum transaction value in USD
            limit: Maximum number of transactions
            start: Start time
            end: End time

        Returns:
            List of WhaleMovement
        """
        if not self.api_key:
            raise ValueError("Whale Alert API key is required")

        # Check cache (shorter TTL for real-time data)
        cache_key = self._make_cache_key("transactions", str(min_value))
        cached = await self._get_cached(cache_key)
        if cached:
            import json

            return [WhaleMovement(**item) for item in json.loads(cached)]

        # Default to last 24 hours
        if not end:
            end = datetime.utcnow()
        if not start:
            start = end - timedelta(hours=24)

        params = {
            "api_key": self.api_key,
            "min_value": min_value,
            "limit": limit,
            "start": int(start.timestamp()),
            "end": int(end.timestamp()),
        }

        response = await self._fetch_with_retry(
            f"{self.API_BASE_URL}/transactions",
            params=params,
        )

        data = response.json()
        transactions = data.get("transactions", [])

        result = []
        for tx in transactions:
            try:
                movement = WhaleMovement(
                    transaction_hash=tx["hash"],
                    symbol=tx["symbol"],
                    amount=float(tx["amount"]),
                    amount_usd=float(tx["amount_usd"]),
                    from_address=tx.get("from", "") or tx.get("from_address", ""),
                    to_address=tx.get("to", "") or tx.get("to_address", ""),
                    exchange=tx.get("exchange"),
                    timestamp=datetime.fromtimestamp(tx["timestamp"]),
                )
                result.append(movement)
            except (KeyError, ValueError, TypeError):
                continue

        # Cache with shorter TTL (5 minutes)
        import json

        await self._set_cached(
            cache_key,
            json.dumps([item.model_dump(mode="json") for item in result]),
            ttl=300,
        )

        return result

    async def fetch_exchange_inflows(
        self,
        exchange: str,
        min_value: int = MIN_VALUE_USD,
    ) -> list[WhaleMovement]:
        """
        Fetch inflows ke specific exchange.

        Args:
            exchange: Exchange name (binance, coinbase, etc.)
            min_value: Minimum transaction value

        Returns:
            List of WhaleMovement going to the exchange
        """
        all_txs = await self.fetch_transactions(min_value=min_value)

        return [
            tx
            for tx in all_txs
            if tx.exchange and tx.exchange.lower() == exchange.lower()
        ]

    async def fetch_exchange_outflows(
        self,
        exchange: str,
        min_value: int = MIN_VALUE_USD,
    ) -> list[WhaleMovement]:
        """
        Fetch outflows dari specific exchange.

        Args:
            exchange: Exchange name (binance, coinbase, etc.)
            min_value: Minimum transaction value

        Returns:
            List of WhaleMovement coming from the exchange
        """
        all_txs = await self.fetch_transactions(min_value=min_value)

        return [
            tx
            for tx in all_txs
            if tx.exchange
            and tx.exchange.lower() == exchange.lower()
            and "from" in tx.from_address.lower()
        ]

    async def fetch(self, min_value: int = MIN_VALUE_USD) -> list[WhaleMovement]:
        """
        Fetch whale transactions.

        Args:
            min_value: Minimum transaction value in USD

        Returns:
            List of WhaleMovement
        """
        return await self.fetch_transactions(min_value=min_value)

    async def get_large_btc_movements(self) -> list[WhaleMovement]:
        """Fetch large BTC movements ($1M+)."""
        txs = await self.fetch_transactions(min_value=1000000)
        return [tx for tx in txs if tx.symbol == "btc"]

    async def get_large_eth_movements(self) -> list[WhaleMovement]:
        """Fetch large ETH movements ($500k+)."""
        txs = await self.fetch_transactions(min_value=500000)
        return [tx for tx in txs if tx.symbol == "eth"]
