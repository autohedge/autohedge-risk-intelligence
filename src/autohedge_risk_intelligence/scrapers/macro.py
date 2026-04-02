"""
Macro data scraper untuk Federal Reserve (FRED) dan economic indicators.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from redis.asyncio import Redis

from autohedge_risk_intelligence.config import settings
from autohedge_risk_intelligence.models import MacroData
from autohedge_risk_intelligence.scrapers.base import BaseScraper


class MacroScraper(BaseScraper):
    """
    Scraper untuk macro economic data:
    - Federal Reserve Economic Data (FRED)
    - CPI/Employment data
    - TradingEconomics indicators
    """

    FRED_BASE_URL = "https://api.stlouisfed.org/fred/series/observations"
    FRED_SERIES = {
        "CPI": "CPIAUCSL",  # Consumer Price Index
        "UNEMPLOYMENT": "UNRATE",  # Unemployment Rate
        "FED_FUNDS": "FEDFUNDS",  # Federal Funds Rate
        "GDP": "GDP",  # GDP
        "PCE": "PCEPI",  # Personal Consumption Expenditures
    }

    def __init__(self, redis_client: Redis | None = None, api_key: str | None = None) -> None:
        """Initialize macro scraper."""
        super().__init__(redis_client)
        self.api_key = api_key or settings.fred_api_key

    async def fetch_fred_series(
        self,
        series_id: str,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[MacroData]:
        """
        Fetch data series dari FRED API.

        Args:
            series_id: FRED series ID (e.g., "CPIAUCSL")
            start_date: Start date for data
            end_date: End date for data

        Returns:
            List of MacroData
        """
        if not self.api_key:
            raise ValueError("FRED API key is required")

        # Check cache
        cache_key = self._make_cache_key("fred", series_id)
        cached = await self._get_cached(cache_key)
        if cached:
            return [MacroData(**item) for item in json.loads(cached)]

        # Default to last 30 days
        if not end_date:
            end_date = datetime.now(timezone.utc)
        if not start_date:
            start_date = end_date - timedelta(days=30)

        params = {
            "series_id": series_id,
            "api_key": self.api_key,
            "file_type": "json",
            "observation_start": start_date.strftime("%Y-%m-%d"),
            "observation_end": end_date.strftime("%Y-%m-%d"),
        }

        response = await self._fetch_with_retry(
            f"{self.FRED_BASE_URL}", params=params
        )

        data = response.json()
        observations = data.get("observations", [])

        result = []
        prev_value = None

        for obs in observations:
            if obs.get("value") == ".":
                continue

            try:
                value = float(obs["value"])
                macro = MacroData(
                    indicator=series_id,
                    value=value,
                    previous_value=prev_value,
                    timestamp=datetime.strptime(obs["date"], "%Y-%m-%d"),
                    source="FRED",
                )
                result.append(macro)
                prev_value = value
            except (ValueError, KeyError):
                continue

        # Cache result
        await self._set_cached(
            cache_key,
            json.dumps([item.model_dump(mode="json") for item in result]),
            ttl=3600,  # 1 hour
        )

        return result

    async def fetch_latest_cpi(self) -> MacroData | None:
        """Fetch latest CPI data."""
        data = await self.fetch_fred_series(self.FRED_SERIES["CPI"])
        return data[-1] if data else None

    async def fetch_latest_unemployment(self) -> MacroData | None:
        """Fetch latest unemployment rate."""
        data = await self.fetch_fred_series(self.FRED_SERIES["UNEMPLOYMENT"])
        return data[-1] if data else None

    async def fetch_latest_fed_funds(self) -> MacroData | None:
        """Fetch latest Fed Funds rate."""
        data = await self.fetch_fred_series(self.FRED_SERIES["FED_FUNDS"])
        return data[-1] if data else None

    async def fetch(self, indicator: str = "CPI") -> list[MacroData]:
        """
        Fetch macro data untuk given indicator.

        Args:
            indicator: Indicator name (CPI, UNEMPLOYMENT, FED_FUNDS, GDP, PCE)

        Returns:
            List of MacroData
        """
        series_id = self.FRED_SERIES.get(indicator.upper())
        if not series_id:
            raise ValueError(f"Unknown indicator: {indicator}")

        return await self.fetch_fred_series(series_id)

    async def fetch_all_indicators(self) -> dict[str, MacroData | None]:
        """Fetch all major indicators."""
        return {
            "cpi": await self.fetch_latest_cpi(),
            "unemployment": await self.fetch_latest_unemployment(),
            "fed_funds": await self.fetch_latest_fed_funds(),
        }
