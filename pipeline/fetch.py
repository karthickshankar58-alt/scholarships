"""
fetch.py — URL verifier and content cache.

Given sources.json, fetches each URL and stores raw text in cache/{hash}.txt
along with metadata (fetched_at, http_status, content_hash). Uses requests
first (fast), falls back to Playwright when the page needs JavaScript.

Also produces a `fetch_report.json` summarising status per source, so we can
see at a glance which URLs are live, dead, or gated behind login.
"""

import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

ROOT = Path(__file__).parent
CACHE = ROOT / "cache"
SOURCES = ROOT / "sources.json"
REPORT = ROOT / "fetch_report.json"

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Safari/605.1.15")

CACHE.mkdir(exist_ok=True)


def url_hash(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def sanitize_text(html: str) -> str:
    """Turn a full HTML page into readable text without scripts/styles/nav junk."""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    # collapse blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def is_login_wall(text: str, url: str) -> bool:
    hints = ["sign in to continue", "please log in", "create an account to view",
             "signup to view", "login to see", "join to unlock"]
    t = text.lower()[:4000]
    return any(h in t for h in hints)


def is_squat_or_dead(text: str, status: int) -> bool:
    if status >= 400:
        return True
    hints = ["domain is for sale", "buy this domain", "godaddy", "parked domain",
             "coming soon", "under construction"]
    t = text.lower()[:2000]
    return any(h in t for h in hints)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8), reraise=True)
def fetch_requests(url: str, timeout: int = 20) -> tuple[int, str]:
    r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"},
                     timeout=timeout, allow_redirects=True)
    return r.status_code, r.text


def fetch_playwright(url: str, timeout_ms: int = 25000) -> tuple[int, str]:
    """Fallback for JS-rendered pages. Requires: pip install playwright; playwright install chromium"""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return 0, "PLAYWRIGHT_NOT_INSTALLED"
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True)
            page = b.new_page(user_agent=UA)
            resp = page.goto(url, wait_until="networkidle", timeout=timeout_ms)
            html = page.content()
            b.close()
            return (resp.status if resp else 0), html
    except Exception as e:
        return 0, f"PLAYWRIGHT_ERROR: {e}"


def fetch_one(source: dict, use_playwright_fallback: bool = False) -> dict:
    url = source["url"]
    sid = source["id"]
    result = {
        "id": sid,
        "url": url,
        "domain": urlparse(url).netloc,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "status": None,
        "outcome": None,
        "cache_file": None,
        "content_bytes": 0,
        "content_hash": None,
    }

    try:
        status, html = fetch_requests(url)
    except Exception as e:
        result["status"] = 0
        result["outcome"] = f"requests_failed: {type(e).__name__}"
        return result

    text = sanitize_text(html) if html else ""

    # Retry with playwright if content looks empty or JS-heavy
    if use_playwright_fallback and (len(text) < 300 or "<div id=\"__next\"" in html or "window.__NUXT__" in html):
        p_status, p_html = fetch_playwright(url)
        if p_status and p_status < 400 and not p_html.startswith("PLAYWRIGHT_"):
            status, html = p_status, p_html
            text = sanitize_text(html)
            result["outcome_note"] = "used_playwright_fallback"

    result["status"] = status

    if is_squat_or_dead(text, status):
        result["outcome"] = "dead_or_squat"
        return result
    if is_login_wall(text, url):
        result["outcome"] = "login_wall"
        return result
    if not text:
        result["outcome"] = "empty_content"
        return result

    # Cache text (much smaller than raw HTML)
    cache_file = CACHE / f"{url_hash(url)}.txt"
    cache_file.write_text(text, encoding="utf-8")
    result["cache_file"] = str(cache_file.relative_to(ROOT))
    result["content_bytes"] = len(text)
    result["content_hash"] = hashlib.sha256(text.encode()).hexdigest()[:16]
    result["outcome"] = "ok"
    return result


def run(limit: int | None = None, use_playwright: bool = False, only_ids: list[str] | None = None):
    sources = json.loads(SOURCES.read_text())["sources"]
    if only_ids:
        sources = [s for s in sources if s["id"] in only_ids]
    if limit:
        sources = sources[:limit]

    print(f"[fetch] {len(sources)} sources queued (playwright_fallback={use_playwright})")
    results = []
    for i, source in enumerate(sources, 1):
        print(f"  [{i:>3}/{len(sources)}] {source['id']:40s} -> ", end="", flush=True)
        r = fetch_one(source, use_playwright_fallback=use_playwright)
        outcome = r["outcome"] or "?"
        print(f"{r['status']:>4} {outcome:<20} {r['content_bytes']:>6} bytes")
        results.append(r)
        time.sleep(0.5)  # be polite

    REPORT.write_text(json.dumps({
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(results),
        "by_outcome": {o: sum(1 for r in results if r["outcome"] == o)
                       for o in {r["outcome"] for r in results}},
        "results": results,
    }, indent=2))
    print(f"[fetch] Report written to {REPORT}")


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]
    limit = None
    only_ids = None
    use_pw = "--playwright" in args
    for a in args:
        if a.startswith("--limit="):
            limit = int(a.split("=", 1)[1])
        if a.startswith("--only="):
            only_ids = a.split("=", 1)[1].split(",")
    run(limit=limit, use_playwright=use_pw, only_ids=only_ids)
