"""The run-to-run comparison and the simulated baseline."""

from __future__ import annotations

import pandas as pd
import pytest

from shelfwatch.compare import CHANGE_TYPES, change_counts, compare
from shelfwatch.crawl import products_frame
from shelfwatch.simulate import PLANT, simulate_previous


def frame(*rows: tuple) -> pd.DataFrame:
    """Rows of (upc, title, price, in_stock, stock_count)."""
    return products_frame(
        [
            {
                "upc": upc,
                "title": title,
                "category": "Travel",
                "price_gbp": price,
                "in_stock": in_stock,
                "stock_count": stock,
                "rating": 3,
                "reviews": 0,
                "url": f"https://example.test/{upc}",
                "scraped_at": "2026-12-08T18:02Z",
            }
            for upc, title, price, in_stock, stock in rows
        ]
    )


def test_every_change_type():
    before = frame(
        ("A", "Up", 10.00, True, 5),
        ("B", "Down", 20.00, True, 5),
        ("C", "Sells out", 15.00, True, 2),
        ("D", "Comes back", 15.00, False, 0),
        ("E", "Fewer", 15.00, True, 9),
        ("F", "More", 15.00, True, 4),
        ("G", "Gone", 30.00, True, 1),
        ("H", "Same", 12.34, True, 7),
    )
    after = frame(
        ("A", "Up", 11.00, True, 5),
        ("B", "Down", 15.00, True, 5),
        ("C", "Sells out", 15.00, False, 0),
        ("D", "Comes back", 15.00, True, 3),
        ("E", "Fewer", 15.00, True, 2),
        ("F", "More", 15.00, True, 8),
        ("H", "Same", 12.344, True, 7),  # under a penny: not a change
        ("N", "New", 9.99, True, 20),
    )
    changes = compare(before, after)
    assert list(changes["change"]) == CHANGE_TYPES
    by_kind = changes.set_index("change")
    assert by_kind.loc["price_up", "change_pct"] == 10.0
    assert by_kind.loc["price_down", "change_pct"] == -25.0
    assert (by_kind.loc["price_down", "old_value"], by_kind.loc["price_down", "new_value"]) == (20.0, 15.0)
    assert (by_kind.loc["sold_out", "old_value"], by_kind.loc["sold_out", "new_value"]) == (2, 0)
    assert by_kind.loc["back_in_stock", "new_value"] == 3
    assert by_kind.loc["stock_down", "change_pct"] == pytest.approx(-77.8)
    assert by_kind.loc["new_listing", "new_value"] == 9.99
    assert by_kind.loc["removed_listing", "old_value"] == 30.0
    assert pd.isna(by_kind.loc["removed_listing", "stock_now"])
    # Low stock: in stock with LOW_STOCK (3) copies or fewer.
    assert bool(by_kind.loc["back_in_stock", "low_stock"]) and bool(by_kind.loc["stock_down", "low_stock"])
    assert not by_kind.loc["sold_out", "low_stock"]
    assert change_counts(changes) == dict.fromkeys(CHANGE_TYPES, 1)


def test_one_product_can_change_price_and_stock():
    before = frame(("A", "Both", 10.00, True, 9))
    after = frame(("A", "Both", 12.00, True, 1))
    assert list(compare(before, after)["change"]) == ["price_up", "stock_down"]


def test_identical_snapshots_have_no_changes():
    snap = frame(("A", "Same", 10.0, True, 5), ("B", "Same too", 11.0, False, 0))
    changes = compare(snap, snap)
    assert changes.empty
    assert change_counts(changes) == dict.fromkeys(CHANGE_TYPES, 0)


def test_biggest_moves_come_first_within_a_kind():
    before = frame(("A", "Small", 10.0, True, 5), ("B", "Big", 10.0, True, 5))
    after = frame(("A", "Small", 10.5, True, 5), ("B", "Big", 13.0, True, 5))
    assert list(compare(before, after)["title"]) == ["Big", "Small"]


def test_missing_values_are_not_reported_as_changes():
    before = frame(("A", "Unknown price", None, True, None))
    after = frame(("A", "Unknown price", 10.0, True, 4))
    assert compare(before, after).empty


def test_simulated_baseline_plants_exactly_the_listed_changes():
    current = frame(*[(f"U{i:03}", f"Book {i}", 10 + i % 50, True, 1 + i % 22) for i in range(200)])
    previous, when, planted = simulate_previous(current)
    assert str(when) == "2026-12-01"
    assert set(previous["scraped_at"]) == {"2026-12-01T18:02Z"}
    changes = compare(previous, current)
    found = sorted(zip(changes["change"], changes["upc"], strict=True))
    assert found == sorted((p["change"], p["upc"]) for p in planted)
    counts = change_counts(changes)
    assert counts == {kind: PLANT.get(kind, 0) for kind in CHANGE_TYPES}
    # Same seed, same baseline.
    again, _, _ = simulate_previous(current)
    pd.testing.assert_frame_equal(previous, again)
