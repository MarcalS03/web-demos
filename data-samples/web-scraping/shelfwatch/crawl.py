"""Walk the catalogue page by page, fetch every product page, and build one clean table.

The crawl follows each page's "next" link (stopping at a repeated page, so a loop can never
run forever), collects the product links in order, visits each product once, and drops
duplicates by UPC. Anything odd is written to an issue list rather than stopping the run:
pages that failed, links robots.txt forbids, fields a page did not have, values that made
no sense, and duplicates removed.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

import pandas as pd

from . import config
from .fetch import Fetcher
from .parse import parse_listing, parse_product


@dataclass
class CrawlResult:
    products: pd.DataFrame
    issues: pd.DataFrame
    log: dict


ISSUE_COLUMNS = ["kind", "url", "detail"]


def products_frame(records: list[dict]) -> pd.DataFrame:
    """Records -> a DataFrame with the snapshot columns and proper nullable types."""
    df = pd.DataFrame(records, columns=config.PRODUCT_COLUMNS)
    df["price_gbp"] = pd.to_numeric(df["price_gbp"], errors="coerce").astype("float64").round(2)
    df["in_stock"] = df["in_stock"].astype("boolean")
    for column in ("stock_count", "rating", "reviews"):
        df[column] = pd.to_numeric(df[column], errors="coerce").astype("Int64")
    for column in ("upc", "title", "category", "url", "scraped_at"):
        df[column] = df[column].astype("string")
    return df


def crawl(
    fetcher: Fetcher,
    start_url: str = config.START_URL,
    max_pages: int | None = None,
    limit: int | None = None,
    now: datetime | None = None,
    progress: Callable[[str], None] | None = None,
) -> CrawlResult:
    """Crawl from start_url. max_pages caps the catalogue pages, limit caps the products."""
    started = now or datetime.now(UTC)
    clock_start = time.monotonic()
    say = progress or (lambda message: None)
    issues: list[dict] = []

    fetcher.load_robots(start_url)
    say(f"robots.txt: {fetcher.stats.robots}")

    # 1. Catalogue pages: collect product links in order.
    product_urls: list[str] = []
    seen_pages: set[str] = set()
    duplicate_links = 0
    page_url: str | None = start_url
    reported_pages: int | None = None
    while page_url and page_url not in seen_pages:
        if max_pages is not None and len(seen_pages) >= max_pages:
            break
        seen_pages.add(page_url)
        html = fetcher.get(page_url)
        if html is None:
            issues.append({"kind": "page failed", "url": page_url, "detail": "catalogue page could not be fetched"})
            break
        listing = parse_listing(html, page_url)
        reported_pages = listing.pages or reported_pages
        for url in listing.product_urls:
            if url in product_urls:
                duplicate_links += 1
            else:
                product_urls.append(url)
        say(
            f"catalogue page {listing.page or len(seen_pages)} of {reported_pages or '?'}: {len(product_urls)} products"
        )
        if limit is not None and len(product_urls) >= limit:
            break
        page_url = listing.next_url
    if limit is not None:
        product_urls = product_urls[:limit]

    # 2. Product pages.
    records: list[dict] = []
    seen_keys: dict[str, str] = {}
    missing_fields = 0
    for number, url in enumerate(product_urls, start=1):
        html = fetcher.get(url)
        if html is None:
            kind = "blocked by robots.txt" if url in fetcher.stats.blocked_by_robots else "page failed"
            issues.append({"kind": kind, "url": url, "detail": "product page skipped"})
            continue
        parsed = parse_product(html, url)
        for name in parsed.missing:
            missing_fields += 1
            issues.append({"kind": "missing field", "url": url, "detail": f"{name} not found on the page; left blank"})
        for problem in parsed.problems:
            issues.append({"kind": "bad value", "url": url, "detail": f"{problem}; left blank"})
        key = parsed.record["upc"] or url
        if key in seen_keys:
            issues.append({"kind": "duplicate", "url": url, "detail": f"same UPC as {seen_keys[key]}; dropped"})
            continue
        seen_keys[key] = url
        records.append({**parsed.record, "scraped_at": started.strftime("%Y-%m-%dT%H:%MZ")})
        if number % 50 == 0 or number == len(product_urls):
            say(f"product pages: {number} of {len(product_urls)}")

    stats = fetcher.stats
    duplicates = sum(1 for issue in issues if issue["kind"] == "duplicate")
    log = {
        "source": config.SITE_NAME,
        "start_url": start_url,
        "started_at": started.strftime("%Y-%m-%d %H:%M UTC"),
        "duration_seconds": round(time.monotonic() - clock_start),
        "robots_txt": stats.robots,
        "user_agent": fetcher.user_agent,
        "delay_seconds": fetcher.delay,
        "catalogue_pages": len(seen_pages),
        "catalogue_pages_reported": reported_pages,
        "product_links": len(product_urls),
        "duplicate_links_skipped": duplicate_links,
        "products": len(records),
        "duplicates_dropped": duplicates,
        "missing_fields": missing_fields,
        "pages_failed": sum(1 for issue in issues if issue["kind"] == "page failed"),
        "blocked_by_robots": len(stats.blocked_by_robots),
        "requests": stats.requests,
        "cache_hits": stats.cache_hits,
        "retries": stats.retries,
        "megabytes": round(stats.bytes / 1_000_000, 1),
    }
    return CrawlResult(products=products_frame(records), issues=pd.DataFrame(issues, columns=ISSUE_COLUMNS), log=log)
