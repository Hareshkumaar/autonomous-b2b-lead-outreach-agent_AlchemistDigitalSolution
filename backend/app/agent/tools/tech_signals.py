import re
from bs4 import BeautifulSoup
from app.agent.tools.cache import RunHtmlCache


def detect_tech_and_signals_impl(html_ref: str, cache: RunHtmlCache, headers: dict | None = None) -> dict:
    """Deterministic tech stack, chat widget, analytics, and SEO/performance gap detector (no AI call)."""
    cached = cache.get(html_ref)
    if not cached:
        return {"ok": False, "error": f"Unknown html_ref: {html_ref}. Call fetch_company_website first."}

    html = cached.html
    low = html.lower()
    hdrs = {k.lower(): str(v).lower() for k, v in (cached.headers or {}).items()}
    if headers:
        hdrs.update({k.lower(): str(v).lower() for k, v in headers.items()})
    hdr_blob = " ".join(f"{k}:{v}" for k, v in hdrs.items())

    # 1. CMS / E-Commerce platform detection
    platform = None
    if "cdn.shopify.com" in low or "shopify.theme" in low or "x-shopify" in hdr_blob:
        platform = "Shopify"
    elif "woocommerce" in low:
        platform = "WooCommerce"
    elif "wp-content" in low or "wp-includes" in low or 'name="generator" content="wordpress' in low:
        platform = "WordPress"
    elif "static.wixstatic.com" in low or "wix.com" in low:
        platform = "Wix"
    elif "squarespace.com" in low or "static1.squarespace" in low:
        platform = "Squarespace"
    elif "mage/cookies" in low or "magento" in low:
        platform = "Magento"

    # 2. Frontend frameworks
    frameworks: list[str] = []
    if "__next_data__" in low or "/_next/static" in low:
        frameworks.append("Next.js")
    if "react" in low or "data-reactroot" in low or "__next_data__" in low:
        frameworks.append("React")
    if "__nuxt" in low or "data-v-" in low or "vue.runtime" in low:
        frameworks.append("Vue")
    if "ng-version" in low or "angular" in low:
        frameworks.append("Angular")
    if "tailwindcss" in low or "--tw-" in low:
        frameworks.append("Tailwind CSS")

    # 3. Analytics & tracking
    analytics: list[str] = []
    if "googletagmanager.com/gtm.js" in low:
        analytics.append("Google Tag Manager")
    if "gtag(" in low or "google-analytics.com" in low or "g-" in re.sub(r"\s+", "", low):
        if "google-analytics" in low or "googletagmanager.com/gtag" in low or "gtag(" in low:
            analytics.append("Google Analytics")
    if "connect.facebook.net" in low or "fbq(" in low:
        analytics.append("Meta Pixel")
    if "static.hotjar.com" in low or "hj(" in low:
        analytics.append("Hotjar")

    # 4. Live chat / conversational widgets
    chat_widget = None
    chat_rules = [
        ("Intercom", ("widget.intercom.io", "intercomsettings")),
        ("Drift", ("js.driftt.com", "drift.load")),
        ("Tawk.to", ("embed.tawk.to",)),
        ("Crisp", ("client.crisp.chat",)),
        ("LiveChat", ("cdn.livechatinc.com",)),
        ("HubSpot Chat", ("js.hs-scripts.com", "hubspotconversations")),
        ("WhatsApp Widget", ("wa.me/", "api.whatsapp.com")),
    ]
    for label, markers in chat_rules:
        if any(m in low for m in markers):
            chat_widget = label
            break

    # 5. SEO & Performance gaps via BeautifulSoup
    soup = BeautifulSoup(html, "lxml")
    seo_gaps: list[str] = []

    title_text = soup.title.get_text(strip=True) if soup.title else ""
    if not title_text:
        seo_gaps.append("Missing <title> tag")

    meta_desc = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    if not meta_desc or not (meta_desc.get("content") or "").strip():
        seo_gaps.append("Missing meta description")

    h1_count = len(soup.find_all("h1"))
    if h1_count == 0:
        seo_gaps.append("No H1 tag on home page")
    elif h1_count > 1:
        seo_gaps.append(f"{h1_count} H1 tags on home page (should be 1)")

    imgs = soup.find_all("img")
    missing_alt = sum(1 for img in imgs if not (img.get("alt") or "").strip())
    if missing_alt > 0:
        seo_gaps.append(f"{missing_alt} images without alt text")

    if not soup.find("meta", attrs={"property": re.compile(r"^og:", re.I)}):
        seo_gaps.append("Missing Open Graph tags")
    if not soup.find("link", attrs={"rel": re.compile(r"^canonical$", re.I)}):
        seo_gaps.append("Missing canonical link tag")
    if not soup.find("meta", attrs={"name": re.compile(r"^viewport$", re.I)}):
        seo_gaps.append("Missing viewport meta tag")
    if "sitemap" not in low:
        seo_gaps.append("No sitemap link detected")

    perf_notes: list[str] = []
    html_kb = round(len(html.encode("utf-8", errors="ignore")) / 1024, 1)
    if html_kb > 400:
        perf_notes.append(f"Large HTML payload ({html_kb} KB)")
    if cached.url.startswith("http://"):
        perf_notes.append("Site served over HTTP instead of HTTPS")
    script_count = len(soup.find_all("script"))
    if script_count > 25:
        perf_notes.append(f"High script tag count ({script_count} scripts)")

    return {
        "ok": True,
        "url": cached.url,
        "platform": platform,
        "frameworks": frameworks,
        "analytics": analytics,
        "chat_widget": chat_widget,
        "seo_gaps": seo_gaps,
        "performance_notes": perf_notes,
        "html_size_kb": html_kb,
    }
