"""
Base scraper class dengan caching dan retry logic.
"""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Any, TypeVar

import httpx
from redis.asyncio import Redis

from autohedge_risk_intelligence.config import settings
from autohedge_risk_intelligence.logging_config import get_logger

logger = get_logger(__name__)
T = TypeVar("T")


class BaseScraper(ABC):
    """
    Base scraper dengan common functionality:
    - HTTP client dengan timeout & retries
    - Redis caching
    - Error handling dengan logging
    """

    def __init__(self, redis_client: Redis | None = None) -> None:
        """Initialize base scraper."""
        self.redis_client = redis_client
        self._client: httpx.AsyncClient | None = None
        self.cache_ttl = settings.redis_cache_ttl
        self._logger = logger.bind(scraper=self.__class__.__name__)

    @property
    def client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None:
            timeout = httpx.Timeout(30.0, connect=10.0)
            limits = httpx.Limits(max_keepalive_connections=20, max_connections=100)
            self._client = httpx.AsyncClient(
                timeout=timeout,
                limits=limits,
                http2=True,  # Enable HTTP/2 for better performance
            )
        return self._client

    async def close(self) -> None:
        """Close HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def _get_cached(self, key: str) -> str | None:
        """Get cached value dari Redis."""
        if not self.redis_client:
            return None
        try:
            value = await self.redis_client.get(key)
            return value.decode() if value else None
        except Exception as e:
            self._logger.warning(
                "redis_get_failed",
                cache_key=key,
                error=str(e),
                error_type=type(e).__name__,
            )
            return None

    async def _set_cached(self, key: str, value: str, ttl: int | None = None) -> None:
        """Set cached value ke Redis."""
        if not self.redis_client:
            return
        try:
            await self.redis_client.setex(key, ttl or self.cache_ttl, value)
        except Exception as e:
            self._logger.warning(
                "redis_set_failed",
                cache_key=key,
                ttl=ttl or self.cache_ttl,
                error=str(e),
                error_type=type(e).__name__,
            )

    def _make_cache_key(self, *parts: str) -> str:
        """Generate cache key."""
        return f"scraper:{self.__class__.__name__}:{':'.join(parts)}"

    async def _fetch_with_retry(
        self,
        url: str,
        method: str = "GET",
        max_retries: int = 3,
        backoff_factor: float = 0.5,
        **kwargs: Any,
    ) -> httpx.Response:
        """
        Fetch dengan retry logic dan exponential backoff.
        """
        last_error = None

        for attempt in range(max_retries):
            try:
                response = await self.client.request(method, url, **kwargs)
                response.raise_for_status()

                if attempt > 0:
                    self._logger.info(
                        "fetch_retry_success",
                        url=url,
                        method=method,
                        attempt=attempt + 1,
                        max_retries=max_retries,
                    )

                return response
            except httpx.HTTPStatusError as e:
                last_error = e
                # Don't retry client errors (4xx)
                if 400 <= e.response.status_code < 500:
                    self._logger.warning(
                        "fetch_client_error",
                        url=url,
                        method=method,
                        status_code=e.response.status_code,
                    )
                    raise
            except (httpx.RequestError, httpx.TimeoutException) as e:
                last_error = e
                self._logger.warning(
                    "fetch_attempt_failed",
                    url=url,
                    method=method,
                    attempt=attempt + 1,
                    max_retries=max_retries,
                    error=str(e),
                    error_type=type(e).__name__,
                )

            # Wait before retry with exponential backoff
            if attempt < max_retries - 1:
                wait_time = backoff_factor * (2**attempt)
                await asyncio.sleep(wait_time)

        self._logger.error(
            "fetch_max_retries_exceeded",
            url=url,
            method=method,
            max_retries=max_retries,
            error=str(last_error),
        )
        raise last_error  # type: ignore

    @abstractmethod
    async def fetch(self, **kwargs: Any) -> list[T] | dict[str, Any]:
        """
        Fetch data dari source.
        Harus diimplementasi oleh subclass.
        """
        raise NotImplementedError

    async def __aenter__(self) -> "BaseScraper":
        """Async context manager entry."""
        return self

    async def __aexit__(self, *args: Any) -> None:
        """Async context manager exit."""
        await self.close()
