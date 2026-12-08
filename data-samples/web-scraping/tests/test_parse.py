"""Parsers against pages saved from the live sandbox, plus edited copies with fields taken out."""

from __future__ import annotations

import pytest
from bs4 import BeautifulSoup

from helpers import FIXTURES, read_fixture
from shelfwatch.fetch import decode_html
from shelfwatch.parse import parse_availability, parse_listing, parse_price, parse_product, parse_rating

PAGE_1 = "https://books.toscrape.com/catalogue/page-1.html"
PAGE_50 = "https://books.toscrape.com/catalogue/page-50.html"
PRODUCT = "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"


def without(html: str, *selectors: str) -> str:
    """The page with every element matching the selectors removed."""
    soup = BeautifulSoup(html, "html.parser")
    for selector in selectors:
        for tag in soup.select(selector):
            tag.decompose()
    return str(soup)


def replace_text(html: str, selector: str, text: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    soup.select_one(selector).string = text
    return str(soup)


# ---------- single values ----------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("£51.77", 51.77),
        ("Â£51.77", 51.77),
        ("£1,051.50", 1051.5),
        ("£10", 10.0),
        ("", None),
        (None, None),
        ("n/a", None),
    ],
)
def test_parse_price(text, expected):
    assert parse_price(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("In stock (22 available)", (True, 22)),
        ("  In stock\n   (1 available) ", (True, 1)),
        ("In stock", (True, None)),
        ("Out of stock", (False, 0)),
        ("Currently unavailable", (False, 0)),
        ("Pre-order", (None, None)),
        ("", (None, None)),
    ],
)
def test_parse_availability(text, expected):
    assert parse_availability(text) == expected


def test_parse_rating():
    soup = BeautifulSoup('<p class="star-rating Four"></p><p class="star-rating"></p>', "html.parser")
    first, second = soup.find_all("p")
    assert parse_rating(first) == 4
    assert parse_rating(second) is None
    assert parse_rating(None) is None


# ---------- listing pages ----------


def test_listing_first_page():
    listing = parse_listing(read_fixture("listing-page-1.html"), PAGE_1)
    assert len(listing.product_urls) == 20
    assert listing.product_urls[0] == PRODUCT
    assert all(url.startswith("https://books.toscrape.com/catalogue/") for url in listing.product_urls)
    assert listing.next_url == "https://books.toscrape.com/catalogue/page-2.html"
    assert (listing.page, listing.pages) == (1, 50)


def test_listing_last_page_has_no_next_link():
    listing = parse_listing(read_fixture("listing-page-50.html"), PAGE_50)
    assert len(listing.product_urls) == 20
    assert listing.next_url is None
    assert (listing.page, listing.pages) == (50, 50)


def test_listing_without_pager_still_returns_products():
    html = without(read_fixture("listing-page-1.html"), "ul.pager")
    listing = parse_listing(html, PAGE_1)
    assert len(listing.product_urls) == 20
    assert listing.next_url is None
    assert listing.page is None


# ---------- product pages ----------


def test_product_page(product_html):
    parsed = parse_product(product_html, PRODUCT)
    assert parsed.record == {
        "upc": "a897fe39b1053632",
        "title": "A Light in the Attic",
        "category": "Poetry",
        "price_gbp": 51.77,
        "in_stock": True,
        "stock_count": 22,
        "rating": 3,
        "reviews": 0,
        "url": PRODUCT,
    }
    assert parsed.missing == []
    assert parsed.problems == []


def test_product_page_decoded_from_bytes_keeps_the_pound_sign():
    # The sandbox sends Content-Type: text/html with no charset; the pages are UTF-8.
    raw = (FIXTURES / "product-a-light-in-the-attic.html").read_bytes()
    html = decode_html(raw, "text/html")
    assert "Â£" not in html
    assert parse_product(html, PRODUCT).record["price_gbp"] == 51.77
    assert decode_html("£5".encode("latin-1"), "text/html; charset=ISO-8859-1") == "£5"
    assert decode_html(b"ok", "text/html; charset=not-a-charset") == "ok"


def test_missing_fields_become_blank_and_are_reported(product_html):
    html = without(product_html, "p.star-rating", "p.availability", "ul.breadcrumb", "table.table")
    parsed = parse_product(html, PRODUCT)
    record = parsed.record
    assert record["title"] == "A Light in the Attic"
    assert record["price_gbp"] == 51.77
    assert record["rating"] is None
    assert record["in_stock"] is None and record["stock_count"] is None
    assert record["category"] is None and record["upc"] is None and record["reviews"] is None
    assert set(parsed.missing) == {"rating", "in_stock", "category", "upc", "reviews"}


def test_price_falls_back_to_the_information_table(product_html):
    html = without(product_html, "p.price_color")
    assert parse_product(html, PRODUCT).record["price_gbp"] == 51.77


def test_zero_price_is_rejected_not_kept(product_html):
    html = replace_text(product_html, "div.product_main p.price_color", "£0.00")
    parsed = parse_product(html, PRODUCT)
    assert parsed.record["price_gbp"] is None
    assert parsed.problems and "not a positive amount" in parsed.problems[0]


def test_in_stock_without_a_count(product_html):
    html = replace_text(product_html, "div.product_main p.availability", "In stock")
    parsed = parse_product(html, PRODUCT)
    assert parsed.record["in_stock"] is True
    assert parsed.record["stock_count"] is None
    assert "stock_count" in parsed.missing


def test_out_of_stock_product(product_html):
    html = replace_text(product_html, "div.product_main p.availability", "Out of stock")
    parsed = parse_product(html, PRODUCT)
    assert (parsed.record["in_stock"], parsed.record["stock_count"]) == (False, 0)
    assert parsed.missing == []


def test_unrecognised_availability_is_reported(product_html):
    html = replace_text(product_html, "div.product_main p.availability", "Ships in 3 weeks")
    parsed = parse_product(html, PRODUCT)
    assert parsed.record["in_stock"] is None
    assert any("unrecognised availability" in problem for problem in parsed.problems)


def test_empty_page_does_not_crash():
    parsed = parse_product("<html><body></body></html>", PRODUCT)
    assert parsed.record["url"] == PRODUCT
    assert "title" in parsed.missing and "price_gbp" in parsed.missing
