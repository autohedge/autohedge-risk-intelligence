"""
Data scrapers untuk external data sources.
"""

from __future__ import annotations

from autohedge_risk_intelligence.scrapers.base import BaseScraper
from autohedge_risk_intelligence.scrapers.dune import DuneAnalyticsScraper
from autohedge_risk_intelligence.scrapers.macro import MacroScraper
from autohedge_risk_intelligence.scrapers.sentiment import SentimentScraper
from autohedge_risk_intelligence.scrapers.unlocks import TokenUnlockScraper
from autohedge_risk_intelligence.scrapers.whale import WhaleAlertScraper

__all__ = [
    "BaseScraper",
    "MacroScraper",
    "WhaleAlertScraper",
    "SentimentScraper",
    "TokenUnlockScraper",
    "DuneAnalyticsScraper",
]
