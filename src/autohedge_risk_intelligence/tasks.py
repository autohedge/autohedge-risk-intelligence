"""
Celery tasks untuk background processing.

Tasks include:
- Periodic data fetching dari scrapers
- Event processing dan classification
- Risk score updates
"""

from celery import Celery

from autohedge_risk_intelligence.config import settings

# Create Celery app
celery_app = Celery(
    "autohedge_risk_intelligence",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

# Configure Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    task_track_started=True,
    task_time_limit=settings.celery_task_timeout,
    worker_prefetch_multiplier=4,
    worker_max_tasks_per_child=1000,
)


@celery_app.task(name="fetch_macro_data")
def fetch_macro_data_task(indicator: str = "CPI") -> dict:
    """
    Fetch macro economic data dalam background.

    Args:
        indicator: Economic indicator (CPI, UNEMPLOYMENT, etc.)

    Returns:
        Fetched data
    """
    from autohedge_risk_intelligence.scrapers.macro import MacroScraper

    scraper = MacroScraper()
    # Run sync wrapper for async
    import asyncio

    try:
        data = asyncio.run(scraper.fetch(indicator))
        return {"status": "success", "data": data, "indicator": indicator}
    except Exception as e:
        return {"status": "error", "error": str(e), "indicator": indicator}


@celery_app.task(name="fetch_whale_movements")
def fetch_whale_movements_task(min_value: int = 500000) -> dict:
    """
    Fetch whale movements dalam background.

    Args:
        min_value: Minimum transaction value in USD

    Returns:
        Fetched whale movements
    """
    from autohedge_risk_intelligence.scrapers.whale import WhaleAlertScraper

    scraper = WhaleAlertScraper()
    import asyncio

    try:
        data = asyncio.run(scraper.fetch_transactions(min_value=min_value))
        return {"status": "success", "data": data, "count": len(data)}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@celery_app.task(name="fetch_sentiment")
def fetch_sentiment_task(source: str = "twitter", query: str = "btc") -> dict:
    """
    Fetch sentiment data dalam background.

    Args:
        source: Data source (twitter, news)
        query: Search query

    Returns:
        Fetched sentiment data
    """
    from autohedge_risk_intelligence.scrapers.sentiment import SentimentScraper

    scraper = SentimentScraper()
    import asyncio

    try:
        data = asyncio.run(scraper.fetch(source, query))
        return {"status": "success", "data": data, "count": len(data)}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@celery_app.task(name="process_risk_events")
def process_risk_events_task(events: list) -> dict:
    """
    Process dan classify risk events.

    Args:
        events: Raw event data

    Returns:
        Processed events with risk scores
    """
    from autohedge_risk_intelligence.services.risk_scoring import RiskScoringService

    service = RiskScoringService()

    try:
        summary = service.get_event_summary(events)
        return {"status": "success", "summary": summary}
    except Exception as e:
        return {"status": "error", "error": str(e)}


# Celery Beat schedule (optional)
celery_app.conf.beat_schedule = {
    "fetch-macro-cpi-every-hour": {
        "task": "fetch_macro_data",
        "schedule": 3600,  # Every hour
        "args": ("CPI",),
    },
    "fetch-whale-movements-every-5-minutes": {
        "task": "fetch_whale_movements",
        "schedule": 300,  # Every 5 minutes
    },
    "fetch-sentiment-every-15-minutes": {
        "task": "fetch_sentiment",
        "schedule": 900,  # Every 15 minutes
        "args": ("twitter", "btc"),
    },
}
