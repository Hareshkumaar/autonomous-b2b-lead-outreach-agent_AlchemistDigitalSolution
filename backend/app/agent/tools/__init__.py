from typing import Any, Dict, Optional
from langchain_core.tools import tool
from app.agent.tools.cache import RunHtmlCache
from app.agent.tools.company_news import search_recent_company_news_impl
from app.agent.tools.fetch_website import fetch_company_website_impl
from app.agent.tools.tech_signals import detect_tech_and_signals_impl


def make_research_tools(cache: RunHtmlCache) -> list:
    """Create run-scoped LangChain tools bound to a clean RunHtmlCache instance."""

    @tool
    def fetch_company_website(url: str) -> Dict[str, Any]:
        """Crawl target company homepage and key subpages (/about, /services, /pricing) cleanly."""
        return fetch_company_website_impl(url, cache)

    @tool
    def detect_tech_and_signals(html_ref: str, headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """Inspect cached HTML and response headers for CMS, frameworks, analytics, chat widgets, and SEO gaps."""
        return detect_tech_and_signals_impl(html_ref, cache, headers)

    @tool
    def search_recent_company_news(company_name: str) -> Dict[str, Any]:
        """Query recent public news for product launches, hiring signals, or expansion updates."""
        return search_recent_company_news_impl(company_name)

    return [fetch_company_website, detect_tech_and_signals, search_recent_company_news]
