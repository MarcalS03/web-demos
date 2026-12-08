"""The crawl over a small fake shop: pagination, loops, duplicates, failures and missing fields."""

from __future__ import annotations

from datetime import UTC, datetime

from helpers import FakeResponse, make_fetcher, read_fixture
from shelfwatch.crawl import crawl
from shelfwatch.parse import parse_listing

CAT = "https://books.toscrape.com/catalogue/"
NOW = datetime(2026, 12, 8, 18, 2, tzinfo=UTC)


def listing(links: list[str], next_href: str | None, page: int, pages: int) -> str:
    cards = "".join(f'<article class="product_pod"><h3><a href="{href}">x</a></h3></article>' for href in links)
    pager = f'<li class="current">Page {page} of {pages}</li>'
    if next_href:
        pager += f'<li class="next"><a href="{next_href}">next</a></li>'
    return f'<html><body>{cards}<ul class="pager">{pager}</ul></body></html>'


def product(title: str, upc: str | None, price: str = "£10.00", stock: str = "In stock (5 available)") -> str:
    table = f"<tr><th>UPC</th><td>{upc}</td></tr>" if upc else ""
    table += "<tr><th>Number of reviews</th><td>0</td></tr>"
    return (
        '<html><body><ul class="breadcrumb"><li><a href="/">Home</a></li><li><a href="b">Books</a></li>'
        f'<li><a href="c">Travel</a></li><li class="active">{title}</li></ul>'
        f'<div class="product_main"><h1>{title}</h1><p class="price_color">{price}</p>'
        f'<p class="instock availability">{stock}</p><p class="star-rating Two"></p></div>'
        f'<table class="table">{table}</table></body></html>'
    )


def shop() -> dict:
    """Two catalogue pages; page 2 links back to page 1. Five product links, four products."""
    return {
        CAT + "page-1.html": listing(["a/index.html", "b/index.html", "a/index.html"], "page-2.html", 1, 2),
        CAT + "page-2.html": listing(
            ["a/index.html", "c/index.html", "d/index.html", "e/index.html"], "page-1.html", 2, 2
        ),
        CAT + "a/index.html": product("Alpha", "UPC-A"),
        CAT + "b/index.html": product("Bravo", "UPC-B", price="£12.50", stock="Out of stock"),
        CAT + "c/index.html": product("Charlie (copy of Alpha)", "UPC-A"),
        CAT + "d/index.html": FakeResponse(500),
        CAT + "e/index.html": product("Echo", None),
    }


def run(routes: dict, **kwargs):
    fetcher, session, _ = make_fetcher(routes, max_retries=1)
    return crawl(fetcher, start_url=CAT + "page-1.html", now=NOW, **kwargs), session


def test_crawl_follows_pages_and_cleans_up():
    result, session = run(shop())
    products = result.products
    assert list(products["title"]) == ["Alpha", "Bravo", "Echo"]
    assert list(products["upc"].fillna("")) == ["UPC-A", "UPC-B", ""]
    assert not products.loc[1, "in_stock"]
    assert int(products.loc[1, "stock_count"]) == 0
    assert products.loc[0, "price_gbp"] == 10.0
    assert set(products["scraped_at"]) == {"2026-12-08T18:02Z"}

    kinds = result.issues.groupby("kind").size().to_dict()
    assert kinds == {"duplicate": 1, "page failed": 1, "missing field": 1}
    assert "same UPC as" in result.issues.loc[result.issues["kind"] == "duplicate", "detail"].iloc[0]

    log = result.log
    assert log["catalogue_pages"] == 2  # page 2's link back to page 1 does not loop
    assert log["catalogue_pages_reported"] == 2
    assert log["product_links"] == 5
    assert log["duplicate_links_skipped"] == 1
    assert log["products"] == 3
    assert log["duplicates_dropped"] == 1
    assert log["pages_failed"] == 1
    assert log["missing_fields"] == 1
    assert log["retries"] == 1  # the 500 was retried once
    assert session.calls.count(CAT + "a/index.html") == 1  # the repeated link was fetched once


def test_limit_and_max_pages_stop_early():
    result, session = run(shop(), limit=2)
    assert list(result.products["title"]) == ["Alpha", "Bravo"]
    assert CAT + "page-2.html" not in session.calls

    result, _ = run(shop(), max_pages=1)
    assert result.log["catalogue_pages"] == 1
    assert result.log["product_links"] == 2


def test_a_failed_catalogue_page_ends_the_walk_and_is_logged():
    routes = shop()
    routes[CAT + "page-2.html"] = FakeResponse(404)
    result, _ = run(routes)
    assert list(result.products["title"]) == ["Alpha", "Bravo"]
    assert (result.issues["kind"] == "page failed").sum() == 1


def test_crawl_over_saved_pages():
    # The real first catalogue page, with every product link answered by the saved product page.
    page = read_fixture("listing-page-1.html")
    item = read_fixture("product-a-light-in-the-attic.html")
    routes = {CAT + "page-1.html": page}
    fetcher, _, _ = make_fetcher(routes)
    result = crawl(fetcher, start_url=CAT + "page-1.html", now=NOW, max_pages=1, limit=3)
    assert result.log["product_links"] == 3
    # The three links get 404s from the fake session: logged, not fatal.
    assert result.products.empty
    assert (result.issues["kind"] == "page failed").sum() == 3

    urls = parse_listing(page, CAT + "page-1.html").product_urls[:2]
    fetcher, _, _ = make_fetcher({CAT + "page-1.html": page, urls[0]: item, urls[1]: item})
    result = crawl(fetcher, start_url=CAT + "page-1.html", now=NOW, max_pages=1, limit=2)
    assert list(result.products["title"]) == ["A Light in the Attic"]
    assert result.log["duplicates_dropped"] == 1


def test_robots_txt_blocks_are_logged():
    fetcher, _, _ = make_fetcher(shop(), robots="User-agent: *\nDisallow: /catalogue/b/\n")
    result = crawl(fetcher, start_url=CAT + "page-1.html", now=NOW)
    assert "Bravo" not in set(result.products["title"])
    assert result.log["blocked_by_robots"] == 1
    assert (result.issues["kind"] == "blocked by robots.txt").sum() == 1
