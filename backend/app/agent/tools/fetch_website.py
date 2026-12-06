from concurrent.futures import ThreadPoolExecutor
import re
from urllib.parse import urljoin, urlparse
import httpx
from bs4 import BeautifulSoup
from app.agent.tools.cache import RunHtmlCache
from app.agent.tools.ssrf import validate_public_url

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
SUBPAGE_KEYWORDS = ("about", "services", "pricing", "solutions", "product", "features")


def _extract_page_info(url: str, html: str) -> dict:
    soup = BeautifulSoup(html, "lxml")

    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    meta_desc = ""
    meta_tag = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    if meta_tag and meta_tag.get("content"):
        meta_desc = meta_tag["content"].strip()

    headings = [
        h.get_text(" ", strip=True)
        for h in soup.find_all(["h1", "h2"])[:12]
        if h.get_text(strip=True)
    ]

    # Collect contacts and socials before stripping nav/footer
    raw_text = soup.get_text(" ", strip=True)
    emails = sorted(set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", raw_text)))[:5]
    phones = sorted(set(re.findall(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}", raw_text)))[:5]

    socials = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if any(dom in href.lower() for dom in ("linkedin.com", "twitter.com", "x.com", "instagram.com", "facebook.com", "youtube.com")):
            if href not in socials:
                socials.append(href)

    # Strip noise before extracting clean main body text
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer"]):
        tag.decompose()
    main_text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))[:4000]

    return {
        "url": url,
        "title": title,
        "meta_description": meta_desc,
        "headings": headings,
        "main_text": main_text,
        "emails": emails,
        "phones": phones,
        "socials": socials[:8],
    }


def _pick_subpages(base_url: str, html: str) -> list[str]:
    base_host = urlparse(base_url).netloc.lower()
    soup = BeautifulSoup(html, "lxml")
    found: list[str] = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        label = a.get_text(" ", strip=True).lower()
        target = urljoin(base_url, href)
        parsed = urlparse(target)
        if parsed.scheme not in ("http", "https") or parsed.netloc.lower() != base_host:
            continue
        clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")
        if clean == base_url.rstrip("/"):
            continue
        if any(k in parsed.path.lower() or k in label for k in SUBPAGE_KEYWORDS):
            if clean not in found:
                found.append(clean)
        if len(found) >= 2:
            break
    return found


def fetch_company_website_impl(url: str, cache: RunHtmlCache) -> dict:
    """Crawl homepage plus up to 2 key subpages (/about, /services, /pricing) cleanly."""
    ok, safe_url, reason = validate_public_url(url)
    if not ok:
        return {"ok": False, "error": reason}

    try:
        with httpx.Client(timeout=5.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
            resp = client.get(safe_url)
            if resp.status_code in (401, 403, 429):
                return {"ok": False, "error": "blocked", "status_code": resp.status_code}
            if resp.status_code >= 400:
                return {"ok": False, "error": f"http_{resp.status_code}"}

            home_html = resp.text or ""
            home_headers = {k.lower(): v for k, v in resp.headers.items()}
            home_info = _extract_page_info(str(resp.url), home_html)

            if len(home_info["main_text"]) < 80 and not home_info["title"]:
                return {"ok": False, "error": "page_empty"}

            html_ref = "run_home"
            cache.store(html_ref, str(resp.url), home_html, home_headers)

            pages_fetched = [str(resp.url)]
            sub_urls = _pick_subpages(str(resp.url), home_html)

            def _fetch_sub(sub_url: str):
                ok_sub, safe_sub, _ = validate_public_url(sub_url)
                if not ok_sub:
                    return None
                try:
                    sub_resp = client.get(safe_sub)
                    if sub_resp.status_code < 400 and sub_resp.text:
                        sub_info = _extract_page_info(str(sub_resp.url), sub_resp.text)
                        return str(sub_resp.url), {
                            "url": sub_info["url"],
                            "title": sub_info["title"],
                            "headings": sub_info["headings"][:6],
                            "main_text": sub_info["main_text"][:2500],
                        }
                except Exception:
                    return None
                return None

            sub_summaries = []
            if sub_urls:
                with ThreadPoolExecutor(max_workers=len(sub_urls)) as pool:
                    for item in pool.map(_fetch_sub, sub_urls):
                        if item:
                            pages_fetched.append(item[0])
                            sub_summaries.append(item[1])

            host_guess = urlparse(str(resp.url)).netloc.replace("www.", "").split(".")[0].title()
            company_guess = home_info["title"].split("|")[0].split("-")[0].strip() or host_guess

            return {
                "ok": True,
                "url": str(resp.url),
                "company_name_guess": company_guess[:80],
                "html_ref": html_ref,
                "headers_summary": {
                    "server": home_headers.get("server", ""),
                    "x-powered-by": home_headers.get("x-powered-by", ""),
                    "content-type": home_headers.get("content-type", ""),
                },
                "pages_fetched": pages_fetched,
                "title": home_info["title"],
                "meta_description": home_info["meta_description"],
                "headings": home_info["headings"],
                "main_text": home_info["main_text"],
                "subpages": sub_summaries,
                "contacts": {"emails": home_info["emails"], "phones": home_info["phones"]},
                "socials": home_info["socials"],
            }
    except httpx.TimeoutException:
        return {"ok": False, "error": "timeout"}
    except Exception as exc:
        return {"ok": False, "error": f"fetch_failed: {exc}"}
