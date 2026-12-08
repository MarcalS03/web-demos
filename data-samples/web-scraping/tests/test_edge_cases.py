"""Cases the committed data does not cover: a first run, an unchanged run, a failed run, odd categories."""

from __future__ import annotations

import shutil
import sys
from datetime import date

import pandas as pd
import pytest
from openpyxl import load_workbook

import scrape
from helpers import PROJECT, FakeResponse, make_fetcher
from scrape import build_outputs
from shelfwatch.compare import CHANGE_COLUMNS
from shelfwatch.crawl import ISSUE_COLUMNS, crawl, products_frame
from shelfwatch.store import write_products
from shelfwatch.summary import summarise


def small_catalogue():
    return products_frame(
        [
            {
                "upc": f"U{i}",
                "title": f"Book {i}",
                "category": "Travel" if i % 2 else "Poetry",
                "price_gbp": 10 + i * 4.5,
                "in_stock": True,
                "stock_count": i,
                "rating": 1 + i % 5,
                "reviews": 0,
                "url": f"https://example.test/{i}",
                "scraped_at": "2026-12-08T18:02Z",
            }
            for i in range(1, 9)
        ]
    )


def build(tmp_path, previous):
    """Build every output for small_catalogue() into tmp_path, compared with the previous snapshot."""
    # A crawl of an empty fake shop gives a run log and issue table with every expected field.
    fetcher, _, _ = make_fetcher({})
    result = crawl(fetcher, start_url="https://books.toscrape.com/catalogue/page-1.html")
    shutil.copytree(PROJECT / "assets", tmp_path / "assets", dirs_exist_ok=True)
    return build_outputs(
        small_catalogue(),
        result.issues,
        result.log,
        date(2026, 12, 8),
        previous,
        tmp_path / "output",
        tmp_path / "index.html",
    )


def test_first_run_has_nothing_to_compare(tmp_path):
    written = build(tmp_path, previous=None)
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "First run, so there is nothing to compare with yet." in html
    assert (tmp_path / "output" / "changes.csv").read_text().strip().startswith("change,upc")
    wb = load_workbook(next(path for path in written if path.suffix == ".xlsx"))
    assert wb["Changes"]["A5"].value == "No changes since the last run."
    assert "First run" in wb["Summary"]["A2"].value


def test_unchanged_catalogue_reports_no_changes(tmp_path):
    same = write_products(small_catalogue(), tmp_path / "2026-12-01.csv")
    build(tmp_path, previous=same)
    assert len((tmp_path / "output" / "changes.csv").read_text().strip().splitlines()) == 1
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "Compared with the run of 1 December 2026." in html
    assert "simulated" not in html


def test_a_run_that_scrapes_nothing_writes_nothing(tmp_path, monkeypatch):
    fetcher, _, _ = make_fetcher({"https://books.toscrape.com/catalogue/page-1.html": FakeResponse(503)}, max_retries=0)
    monkeypatch.setattr(scrape, "Fetcher", lambda **kwargs: fetcher)
    monkeypatch.setattr(
        sys, "argv", ["scrape.py", "--out", str(tmp_path / "out"), "--snapshots", str(tmp_path / "snap")]
    )
    with pytest.raises(SystemExit, match="no products were scraped"):
        scrape.main()
    assert not (tmp_path / "out").exists()
    assert not (tmp_path / "snap").exists()


def test_unreadable_robots_txt_stops_before_any_page(tmp_path, monkeypatch):
    fetcher, session, _ = make_fetcher({}, robots=FakeResponse(503), max_retries=0)
    monkeypatch.setattr(scrape, "Fetcher", lambda **kwargs: fetcher)
    monkeypatch.setattr(
        sys, "argv", ["scrape.py", "--out", str(tmp_path / "out"), "--snapshots", str(tmp_path / "snap")]
    )
    with pytest.raises(SystemExit, match="robots.txt"):
        scrape.main()
    assert session.calls == ["https://books.toscrape.com/robots.txt"]


def test_placeholder_categories_are_counted_not_ranked():
    products = small_catalogue()
    products.loc[products.index[:3], "category"] = "Default"
    summary = summarise(
        products,
        pd.DataFrame(columns=CHANGE_COLUMNS),
        {"duplicates_dropped": 0},
        pd.DataFrame(columns=ISSUE_COLUMNS),
        date(2026, 12, 8),
    )
    assert summary.placeholder_products == 3
    assert "Default" in set(summary.by_category["category"])
    assert "Default" not in set(summary.named_categories["category"])
