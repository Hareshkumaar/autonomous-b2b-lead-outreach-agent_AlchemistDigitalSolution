from urllib.parse import quote_plus
import xml.etree.ElementTree as ET
import httpx
from app.config import settings


def _classify_signal(text: str) -> str:
    low = text.lower()
    if any(w in low for w in ("hiring", "careers", "job", "recruiting", "headcount", "support role")):
        return "hiring"
    if any(w in low for w in ("launch", "released", "announces", "new product", "unveils", "collection")):
        return "launch"
    if any(w in low for w in ("expand", "new office", "warehouse", "opens in", "growth", "acquisition")):
        return "expansion"
    if any(w in low for w in ("funding", "series a", "series b", "seed round", "raised", "investment")):
        return "funding"
    return "other"


def search_recent_company_news_impl(company_name: str) -> dict:
    """Search recent public news using Tavily -> DuckDuckGo -> Google News RSS fallback."""
    name = (company_name or "").strip()
    if not name:
        return {"ok": True, "provider": "none", "results": []}

    # 1. Primary: Tavily API if configured
    if settings.tavily_api_key:
        try:
            from tavily import TavilyClient

            client = TavilyClient(api_key=settings.tavily_api_key)
            resp = client.search(
                query=f'"{name}" news OR launch OR hiring OR expansion',
                search_depth="basic",
                max_results=5,
            )
            results = []
            for r in (resp.get("results") or [])[:5]:
                title = r.get("title", "")
                results.append(
                    {
                        "title": title,
                        "source": r.get("url", "").split("/")[2] if r.get("url") else "Web",
                        "date": r.get("published_date", ""),
                        "link": r.get("url", ""),
                        "signal": _classify_signal(f"{title} {r.get('content', '')}"),
                    }
                )
            return {"ok": True, "provider": "tavily", "results": results}
        except Exception:
            pass

    # 2. Secondary: DuckDuckGo Search (no API key required)
    try:
        from duckduckgo_search import DDGS

        results = []
        with DDGS() as ddgs:
            for item in ddgs.news(name, max_results=5):
                title = item.get("title", "")
                results.append(
                    {
                        "title": title,
                        "source": item.get("source", "DuckDuckGo News"),
                        "date": item.get("date", ""),
                        "link": item.get("url", ""),
                        "signal": _classify_signal(f"{title} {item.get('body', '')}"),
                    }
                )
        if results:
            return {"ok": True, "provider": "duckduckgo", "results": results}
    except Exception:
        pass

    # 3. Zero-key fallback: Google News RSS
    try:
        rss_url = f"https://news.google.com/rss/search?q={quote_plus(name)}&hl=en-US&gl=US&ceid=US:en"
        with httpx.Client(timeout=6.0, follow_redirects=True) as client:
            resp = client.get(rss_url)
            if resp.status_code == 200 and resp.text:
                root = ET.fromstring(resp.text)
                results = []
                for item in root.findall("./channel/item")[:5]:
                    title = item.findtext("title") or ""
                    link = item.findtext("link") or ""
                    pub_date = item.findtext("pubDate") or ""
                    src_el = item.find("source")
                    source = src_el.text if src_el is not None and src_el.text else "Google News"
                    results.append(
                        {
                            "title": title,
                            "source": source,
                            "date": pub_date,
                            "link": link,
                            "signal": _classify_signal(title),
                        }
                    )
                return {"ok": True, "provider": "google_news_rss", "results": results}
    except Exception:
        pass

    return {"ok": True, "provider": "none", "results": []}
