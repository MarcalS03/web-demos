"""The committed outputs: complete, sane, and exactly what the code produces from the committed snapshots."""

from __future__ import annotations

import json
import shutil

import pandas as pd
import pytest
from openpyxl import load_workbook

from helpers import PROJECT
from scrape import build_outputs
from shelfwatch import config
from shelfwatch.compare import CHANGE_TYPES, compare
from shelfwatch.simulate import PLANT, simulate_previous
from shelfwatch.store import latest_real_snapshot, previous_snapshot, read_products, snapshot_date, write_products

OUTPUT = PROJECT / "output"
SNAPSHOTS = PROJECT / "snapshots"


@pytest.fixture(scope="module")
def current():
    path = latest_real_snapshot(SNAPSHOTS)
    return path, read_products(path)


def test_the_scraped_catalogue_is_complete_and_clean(current):
    _, products = current
    log = json.loads((OUTPUT / "run_log.json").read_text(encoding="utf-8"))
    assert len(products) == log["products"] == 1000
    assert log["catalogue_pages"] == 50
    assert log["pages_failed"] == 0 and log["blocked_by_robots"] == 0
    assert products["upc"].is_unique
    assert products["url"].is_unique
    for column in ("upc", "title", "category", "price_gbp", "in_stock", "rating", "reviews"):
        assert products[column].notna().all(), column
    assert products["price_gbp"].between(1, 100).all()
    assert products["rating"].between(1, 5).all()
    assert products["category"].nunique() == 50
    assert log["user_agent"] == config.USER_AGENT


def test_products_csv_is_the_latest_snapshot(current):
    path, _ = current
    assert (OUTPUT / "products.csv").read_bytes() == path.read_bytes()


def test_simulated_snapshot_is_reproducible_and_plants_exactly_its_changes(current, tmp_path):
    path, products = current
    previous, when, planted = simulate_previous(products)
    committed = SNAPSHOTS / f"{when.isoformat()}-simulated.csv"
    assert write_products(previous, tmp_path / committed.name).read_bytes() == committed.read_bytes()
    changes = compare(read_products(committed), products)
    assert sorted(zip(changes["change"], changes["upc"], strict=True)) == sorted(
        (item["change"], item["upc"]) for item in planted
    )
    assert changes["change"].value_counts().to_dict() == {kind: n for kind, n in PLANT.items() if n}
    assert previous_snapshot(SNAPSHOTS, snapshot_date(path)) == committed


def test_committed_outputs_match_a_rebuild(current, tmp_path):
    path, products = current
    log = json.loads((OUTPUT / "run_log.json").read_text(encoding="utf-8"))
    issues = pd.read_csv(OUTPUT / "issues.csv", dtype=str, keep_default_na=False)
    shutil.copytree(PROJECT / "assets", tmp_path / "assets")
    previous = previous_snapshot(SNAPSHOTS, snapshot_date(path))
    build_outputs(products, issues, log, snapshot_date(path), previous, tmp_path / "output", tmp_path / "index.html")
    for name in ("products.csv", "changes.csv", "issues.csv", "run_log.json"):
        assert (tmp_path / "output" / name).read_bytes() == (OUTPUT / name).read_bytes(), name
    workbook = f"competitor-prices-{snapshot_date(path).isoformat()}.xlsx"
    assert (tmp_path / "output" / workbook).read_bytes() == (OUTPUT / workbook).read_bytes()
    assert (tmp_path / "index.html").read_text(encoding="utf-8") == (PROJECT / "index.html").read_text(encoding="utf-8")


def test_workbook_sheets_and_numbers_agree(current):
    path, products = current
    wb = load_workbook(OUTPUT / f"competitor-prices-{snapshot_date(path).isoformat()}.xlsx")
    assert wb.sheetnames == ["Summary", "Products", "Changes", "Categories", "Run log"]
    assert wb["Summary"]["A5"].value == len(products)
    assert wb["Products"].max_row == 4 + len(products)
    changes = pd.read_csv(OUTPUT / "changes.csv")
    assert wb["Changes"].max_row == 4 + len(changes)
    assert set(changes["change"]) <= set(CHANGE_TYPES)
    categories = wb["Categories"]
    assert sum(categories.cell(row=r, column=2).value for r in range(5, categories.max_row + 1)) == len(products)
    assert "simulated" in wb["Summary"]["A2"].value


def test_summary_page_links_to_files_that_exist():
    html = (PROJECT / "index.html").read_text(encoding="utf-8")
    for href in [part.split('"')[0] for part in html.split('href="')[1:]]:
        if href.startswith(("http", "#")):
            continue
        assert (PROJECT / href).exists(), href
    assert "simulated for this demo" in html
