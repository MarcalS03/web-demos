"""Turn Books to Scrape pages into clean, typed values.

Two page types:

- a catalogue (listing) page: the 20 product links on it, the "next" link and "Page 1 of 50";
- a product page: title, price, stock, star rating, category, UPC and number of reviews.

Every field is optional: a missing or unreadable value becomes None and is reported back,
so one odd page never stops the run and nothing is silently guessed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

RATING_WORDS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_PAGE_OF = re.compile(r"Page\s+(\d+)\s+of\s+(\d+)", re.IGNORECASE)
_AVAILABLE = re.compile(r"\((\d+)\s+available\)", re.IGNORECASE)


@dataclass
class ListingPage:
    product_urls: list[str]
    next_url: str | None
    page: int | None
    pages: int | None


@dataclass
class ParsedProduct:
    record: dict
    missing: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


# ---------- single values ----------


def parse_price(text: str | None) -> float | None:
    """'£51.77' -> 51.77. Also copes with 'Â£51.77' (wrong decoding) and '1,051.77'."""
    if not text:
        return None
    match = _NUMBER.search(text.replace(",", ""))
    return round(float(match.group()), 2) if match else None


def parse_availability(text: str | None) -> tuple[bool | None, int | None]:
    """'In stock (22 available)' -> (True, 22); 'In stock' -> (True, None); 'Out of stock' -> (False, 0)."""
    if not text:
        return None, None
    clean = " ".join(text.split()).lower()
    if clean.startswith("out of stock") or "unavailable" in clean:
        return False, 0
    if clean.startswith("in stock"):
        count = _AVAILABLE.search(clean)
        return True, int(count.group(1)) if count else None
    return None, None


def parse_rating(tag: Tag | None) -> int | None:
    """<p class="star-rating Three"> -> 3."""
    if tag is None:
        return None
    for name in tag.get("class", []):
        if name in RATING_WORDS:
            return RATING_WORDS[name]
    return None


def _text(tag: Tag | None) -> str | None:
    if tag is None:
        return None
    text = " ".join(tag.get_text(" ", strip=True).split())
    return text or None


# ---------- pages ----------


def parse_listing(html: str, page_url: str) -> ListingPage:
    soup = BeautifulSoup(html, "html.parser")
    urls: list[str] = []
    for link in soup.select("article.product_pod h3 a[href]"):
        url = urljoin(page_url, link["href"])
        if url not in urls:
            urls.append(url)
    next_link = soup.select_one("ul.pager li.next a[href]")
    page = pages = None
    current = soup.select_one("ul.pager li.current")
    if current is not None:
        match = _PAGE_OF.search(current.get_text(" "))
        if match:
            page, pages = int(match.group(1)), int(match.group(2))
    return ListingPage(
        product_urls=urls,
        next_url=urljoin(page_url, next_link["href"]) if next_link else None,
        page=page,
        pages=pages,
    )


def _info_table(soup: BeautifulSoup) -> dict[str, str]:
    """The 'Product Information' table as {'UPC': 'a897...', 'Availability': '...', ...}."""
    table: dict[str, str] = {}
    for row in soup.select("table.table tr"):
        key, value = row.find("th"), row.find("td")
        if key is not None and value is not None:
            table[_text(key) or ""] = _text(value) or ""
    return table


def _category(soup: BeautifulSoup) -> str | None:
    """The last breadcrumb link before the product: Home > Books > Poetry > (title)."""
    links = [_text(a) for a in soup.select("ul.breadcrumb li a")]
    links = [name for name in links if name and name not in ("Home", "Books")]
    return links[-1] if links else None


def parse_product(html: str, url: str) -> ParsedProduct:
    soup = BeautifulSoup(html, "html.parser")
    main = soup.select_one("div.product_main") or soup
    info = _info_table(soup)
    problems: list[str] = []

    price_text = _text(main.select_one("p.price_color")) or info.get("Price (incl. tax)")
    price = parse_price(price_text)
    if price is not None and price <= 0:
        problems.append(f"price {price_text!r} is not a positive amount")
        price = None

    availability = _text(main.select_one("p.availability")) or info.get("Availability")
    in_stock, stock_count = parse_availability(availability)
    if availability and in_stock is None:
        problems.append(f"unrecognised availability {availability!r}")

    reviews_text = info.get("Number of reviews")
    reviews = int(reviews_text) if reviews_text and reviews_text.isdigit() else None

    record = {
        "upc": info.get("UPC") or None,
        "title": _text(main.select_one("h1")),
        "category": _category(soup),
        "price_gbp": price,
        "in_stock": in_stock,
        "stock_count": stock_count,
        "rating": parse_rating(main.select_one("p.star-rating")),
        "reviews": reviews,
        "url": url,
    }
    # stock_count is legitimately blank when a page says "In stock" without a number.
    missing = [name for name, value in record.items() if value is None and name != "stock_count"]
    if in_stock and stock_count is None:
        missing.append("stock_count")
    return ParsedProduct(record=record, missing=missing, problems=problems)
