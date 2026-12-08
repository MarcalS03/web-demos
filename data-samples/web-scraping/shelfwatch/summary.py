"""The numbers both reports show: counts, price ranges, categories, stock and what changed."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd

from . import config
from .compare import change_counts

PRICE_BANDS = [(0, 20), (20, 30), (30, 40), (40, 50), (50, 60)]


@dataclass
class Summary:
    run_date: date
    previous_date: date | None
    previous_simulated: bool
    products: int
    categories: int
    in_stock: int
    out_of_stock: int
    units: int
    low_stock: int
    price_min: float
    price_q1: float
    price_median: float
    price_q3: float
    price_max: float
    price_bands: list[tuple[str, int]]
    by_category: pd.DataFrame
    by_rating: pd.DataFrame
    low_stock_items: pd.DataFrame
    changes: pd.DataFrame
    counts: dict[str, int]
    log: dict
    issues: pd.DataFrame

    @property
    def price_changes(self) -> int:
        return self.counts["price_up"] + self.counts["price_down"]

    @property
    def stock_changes(self) -> int:
        return sum(self.counts[kind] for kind in ("sold_out", "back_in_stock", "stock_down", "stock_up"))

    @property
    def named_categories(self) -> pd.DataFrame:
        """by_category without the catch-all placeholder categories, for the category insights."""
        return self.by_category[~self.by_category["category"].isin(config.PLACEHOLDER_CATEGORIES)]

    @property
    def placeholder_products(self) -> int:
        """Products filed under a placeholder category instead of a real genre."""
        placeholders = self.by_category["category"].isin(config.PLACEHOLDER_CATEGORIES)
        return int(self.by_category.loc[placeholders, "products"].sum())

    @property
    def listing_changes(self) -> int:
        return self.counts["new_listing"] + self.counts["removed_listing"]


def _band_label(low: int, high: int) -> str:
    return f"under £{high}" if low == 0 else f"£{low}-{high}"


def summarise(
    products: pd.DataFrame,
    changes: pd.DataFrame,
    log: dict,
    issues: pd.DataFrame,
    run_date: date,
    previous_date: date | None = None,
    previous_simulated: bool = False,
) -> Summary:
    prices = products["price_gbp"].dropna().astype(float)
    in_stock = products["in_stock"].fillna(False).astype(bool)
    stock = products["stock_count"].fillna(0).astype(int)
    low = products[in_stock & products["stock_count"].notna() & (stock <= config.LOW_STOCK)]

    bands = []
    for low_edge, high_edge in PRICE_BANDS:
        count = int(((prices >= low_edge) & (prices < high_edge)).sum())
        bands.append((_band_label(low_edge, high_edge), count))
    if (prices >= PRICE_BANDS[-1][1]).any():
        bands.append((f"£{PRICE_BANDS[-1][1]}+", int((prices >= PRICE_BANDS[-1][1]).sum())))

    by_category = (
        products.assign(units=stock.where(in_stock, 0), price=products["price_gbp"].astype(float))
        .groupby("category", dropna=False)
        .agg(
            products=("upc", "size"),
            min_price=("price", "min"),
            median_price=("price", "median"),
            max_price=("price", "max"),
            avg_price=("price", "mean"),
            units=("units", "sum"),
            avg_rating=("rating", "mean"),
        )
        .reset_index()
        .sort_values(["products", "category"], ascending=[False, True])
        .reset_index(drop=True)
    )
    by_category["category"] = by_category["category"].fillna("(no category)")
    by_category["avg_price"] = by_category["avg_price"].round(2)
    by_category["median_price"] = by_category["median_price"].round(2)
    by_category["avg_rating"] = by_category["avg_rating"].astype(float).round(1)

    by_rating = (
        products.dropna(subset=["rating"])
        .assign(price=lambda df: df["price_gbp"].astype(float))
        .groupby("rating")
        .agg(products=("upc", "size"), avg_price=("price", "mean"), median_price=("price", "median"))
        .reset_index()
    )
    by_rating["avg_price"] = by_rating["avg_price"].round(2)
    by_rating["median_price"] = by_rating["median_price"].round(2)

    low_items = low.sort_values(["stock_count", "title"])[["title", "category", "stock_count", "price_gbp", "upc"]]

    return Summary(
        run_date=run_date,
        previous_date=previous_date,
        previous_simulated=previous_simulated,
        products=len(products),
        categories=int(products["category"].nunique()),
        in_stock=int(in_stock.sum()),
        out_of_stock=int((~in_stock).sum()),
        units=int(stock.where(in_stock, 0).sum()),
        low_stock=len(low),
        price_min=float(prices.min()),
        price_q1=round(float(prices.quantile(0.25)), 2),
        price_median=round(float(prices.median()), 2),
        price_q3=round(float(prices.quantile(0.75)), 2),
        price_max=float(prices.max()),
        price_bands=bands,
        by_category=by_category,
        by_rating=by_rating,
        low_stock_items=low_items.reset_index(drop=True),
        changes=changes,
        counts=change_counts(changes),
        log=log,
        issues=issues,
    )
