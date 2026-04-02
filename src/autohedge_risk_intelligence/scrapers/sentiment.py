"""
Sentiment analysis scraper untuk Twitter, Discord, dan News.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from redis.asyncio import Redis

from autohedge_risk_intelligence.config import settings
from autohedge_risk_intelligence.logging_config import get_logger
from autohedge_risk_intelligence.models import SentimentData
from autohedge_risk_intelligence.scrapers.base import BaseScraper

logger = get_logger(__name__)


class SentimentScraper(BaseScraper):
    """
    Scraper untuk sentiment analysis dari berbagai sources.

    Sources:
    - Twitter/X API v2
    - Discord webhooks
    - News API
    - CryptoCompare social stats
    """

    def __init__(
        self,
        redis_client: Redis | None = None,
        twitter_bearer_token: str | None = None,
        news_api_key: str | None = None,
    ) -> None:
        """Initialize sentiment scraper."""
        super().__init__(redis_client)
        self.twitter_bearer_token = twitter_bearer_token or settings.twitter_bearer_token
        self.news_api_key = news_api_key or settings.news_api_key

    async def fetch_twitter_sentiment(
        self,
        query: str,
        max_results: int = 100,
        lookback_hours: int = 24,
    ) -> list[SentimentData]:
        """
        Fetch Twitter sentiment untuk query.

        Args:
            query: Search query (e.g., "BTC", "Bitcoin", "crypto")
            max_results: Maximum tweets to fetch
            lookback_hours: Hours to look back

        Returns:
            List of SentimentData
        """
        if not self.twitter_bearer_token:
            raise ValueError("Twitter Bearer Token is required")

        cache_key = self._make_cache_key("twitter", query, str(lookback_hours))
        cached = await self._get_cached(cache_key)
        if cached:
            return [SentimentData(**item) for item in json.loads(cached)]

        # Twitter API v2 search
        url = "https://api.twitter.com/2/tweets/search/recent"

        headers = {
            "Authorization": f"Bearer {self.twitter_bearer_token}",
        }

        params = {
            "query": f"{query} -is:retweet lang:en",
            "max_results": min(max_results, 100),
            "tweet.fields": "created_at,public_metrics,context_annotations",
        }

        try:
            response = await self._fetch_with_retry(url, headers=headers, params=params)
            data = response.json()

            result = []
            tweets = data.get("data", [])

            for tweet in tweets:
                # Simple sentiment scoring (can be replaced with ML model)
                sentiment = self._calculate_simple_sentiment(tweet.get("text", ""))

                result.append(
                    SentimentData(
                        source="twitter",
                        content=tweet.get("text", ""),
                        sentiment_score=sentiment,
                        confidence=0.7,  # Placeholder
                        timestamp=datetime.fromisoformat(
                            tweet["created_at"].replace("Z", "+00:00")
                        ),
                        metadata={
                            "tweet_id": tweet["id"],
                            "query": query,
                            "public_metrics": tweet.get("public_metrics", {}),
                        },
                    )
                )

            # Cache with 5 min TTL
            await self._set_cached(
                cache_key,
                json.dumps([item.model_dump(mode="json") for item in result]),
                ttl=300,
            )

            return result

        except Exception as e:
            logger.warning(
                "twitter_fetch_failed",
                query=query,
                error=str(e),
                error_type=type(e).__name__,
            )
            return []

    def _calculate_simple_sentiment(self, text: str) -> float:
        """
        Calculate simple sentiment score dari text.

        Returns -1 (negative) to 1 (positive).
        This is a placeholder - should be replaced with proper ML model.
        """
        positive_words = {
            "bullish",
            "pump",
            "moon",
            "gain",
            "profit",
            "rally",
            "surge",
            "soar",
            "uptrend",
            "breakout",
            "buy",
            "accumulation",
        }
        negative_words = {
            "bearish",
            "dump",
            "crash",
            "loss",
            "fall",
            "drop",
            "decline",
            "downtrend",
            "sell",
            "dumping",
            "collapse",
        }

        text_lower = text.lower()
        words = set(text_lower.split())

        pos_count = len(words & positive_words)
        neg_count = len(words & negative_words)

        if pos_count == 0 and neg_count == 0:
            return 0.0

        total = pos_count + neg_count
        return (pos_count - neg_count) / total

    async def fetch_news_sentiment(
        self,
        query: str = "crypto OR bitcoin OR ethereum",
        lookback_hours: int = 24,
    ) -> list[SentimentData]:
        """
        Fetch news sentiment dari News API.

        Args:
            query: Search query
            lookback_hours: Hours to look back

        Returns:
            List of SentimentData
        """
        if not self.news_api_key:
            raise ValueError("News API key is required")

        cache_key = self._make_cache_key("news", query, str(lookback_hours))
        cached = await self._get_cached(cache_key)
        if cached:
            return [SentimentData(**item) for item in json.loads(cached)]

        url = f"{settings.news_api_base_url}/everything"

        end_date = datetime.now(timezone.utc)
        start_date = end_date - timedelta(hours=lookback_hours)

        params = {
            "q": query,
            "from": start_date.isoformat(),
            "to": end_date.isoformat(),
            "language": "en",
            "sortBy": "popularity",
            "apiKey": self.news_api_key,
        }

        try:
            response = await self._fetch_with_retry(url, params=params)
            data = response.json()

            result = []
            articles = data.get("articles", [])

            for article in articles:
                title = article.get("title", "")
                description = article.get("description", "")
                content = f"{title} {description}"

                sentiment = self._calculate_simple_sentiment(content)

                result.append(
                    SentimentData(
                        source="news",
                        content=title,
                        sentiment_score=sentiment,
                        confidence=0.8,
                        timestamp=datetime.fromisoformat(
                            article["publishedAt"].replace("Z", "+00:00")
                        ),
                        metadata={
                            "source": article.get("source", {}).get("name"),
                            "url": article.get("url"),
                            "description": description,
                        },
                    )
                )

            # Cache
            await self._set_cached(
                cache_key,
                json.dumps([item.model_dump(mode="json") for item in result]),
                ttl=600,  # 10 minutes
            )

            return result

        except Exception as e:
            logger.warning(
                "news_fetch_failed",
                query=query,
                error=str(e),
                error_type=type(e).__name__,
            )
            return []

    async def fetch(self, source: str = "twitter", query: str = "btc") -> list[SentimentData]:
        """
        Fetch sentiment data.

        Args:
            source: Source (twitter, news)
            query: Search query

        Returns:
            List of SentimentData
        """
        if source == "twitter":
            return await self.fetch_twitter_sentiment(query)
        elif source == "news":
            return await self.fetch_news_sentiment(query)
        else:
            raise ValueError(f"Unknown source: {source}")

    async def fetch_aggregate_sentiment(self, query: str = "btc") -> dict[str, float]:
        """
        Fetch aggregate sentiment dari semua sources.

        Returns:
            Dict with average sentiment scores
        """
        twitter_data = await self.fetch_twitter_sentiment(query)
        news_data = await self.fetch_news_sentiment(query)

        all_data = twitter_data + news_data

        if not all_data:
            return {"average": 0.0, "twitter": 0.0, "news": 0.0, "count": 0}

        avg_sentiment = sum(d.sentiment_score for d in all_data) / len(all_data)
        avg_twitter = (
            sum(d.sentiment_score for d in twitter_data) / len(twitter_data)
            if twitter_data
            else 0.0
        )
        avg_news = (
            sum(d.sentiment_score for d in news_data) / len(news_data) if news_data else 0.0
        )

        return {
            "average": round(avg_sentiment, 4),
            "twitter": round(avg_twitter, 4),
            "news": round(avg_news, 4),
            "count": len(all_data),
        }
