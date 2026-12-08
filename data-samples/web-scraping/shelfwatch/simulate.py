"""Build a simulated "last week" snapshot from a real scrape, for the tracker demo.

Books to Scrape never changes its prices or stock, so two real runs a week apart would be
identical and the change report would be empty. To show what the tracker does, this makes
a previous snapshot by copying the real one and planting a known set of differences.
It is labelled as simulated wherever it appears (file name, workbook, page and README).

Only changes that can be planted without inventing products are used: the current run is
real, so a product can look newer (dropped from last week) but not removed or sold out
(every book on the sandbox is in stock). The tests cover those other change types.
"""

from __future__ import annotations

import random
from datetime import date, timedelta

import pandas as pd

# How many of each change to plant, and the seed that picks the products.
PLANT = {
    "price_up": 11,
    "price_down": 7,
    "back_in_stock": 3,
    "stock_down": 9,
    "stock_up": 3,
    "new_listing": 4,
}
SEED = 2026
DAYS_BEFORE = 7


def simulate_previous(
    current: pd.DataFrame, seed: int = SEED, days_before: int = DAYS_BEFORE
) -> tuple[pd.DataFrame, date, list[dict]]:
    """Return (previous snapshot, its date, the planted changes as {change, upc})."""
    rng = random.Random(seed)
    previous = current.copy()
    scraped = pd.to_datetime(current["scraped_at"].dropna().iloc[0])
    when = (scraped - timedelta(days=days_before)).date()
    previous["scraped_at"] = (scraped - timedelta(days=days_before)).strftime("%Y-%m-%dT%H:%MZ")

    in_stock = current[current["in_stock"].fillna(False) & current["stock_count"].notna()]
    pool = sorted(in_stock["upc"].dropna())
    rng.shuffle(pool)
    stock_of = dict(zip(in_stock["upc"], in_stock["stock_count"], strict=True))
    planted: list[dict] = []
    taken: set[str] = set()

    def pick(count: int, keep=lambda upc: True) -> list[str]:
        chosen = [upc for upc in pool if upc not in taken and keep(upc)][:count]
        if len(chosen) < count:
            raise ValueError(f"not enough products to plant {count} changes")
        taken.update(chosen)
        return chosen

    index = {upc: position for position, upc in zip(previous.index, previous["upc"], strict=True)}

    for upc in pick(PLANT["price_up"]):
        rise = rng.uniform(0.03, 0.15)  # last week's price was lower
        price = previous.at[index[upc], "price_gbp"]
        previous.at[index[upc], "price_gbp"] = round(price / (1 + rise), 2)
        planted.append({"change": "price_up", "upc": upc})
    for upc in pick(PLANT["price_down"]):
        cut = rng.uniform(0.04, 0.20)  # last week's price was higher
        price = previous.at[index[upc], "price_gbp"]
        previous.at[index[upc], "price_gbp"] = round(price / (1 - cut), 2)
        planted.append({"change": "price_down", "upc": upc})
    for upc in pick(PLANT["back_in_stock"]):
        previous.at[index[upc], "in_stock"] = False
        previous.at[index[upc], "stock_count"] = 0
        planted.append({"change": "back_in_stock", "upc": upc})
    # Selling fast: products that are low now had more copies last week.
    for upc in pick(PLANT["stock_down"], keep=lambda upc: stock_of[upc] <= 5):
        previous.at[index[upc], "stock_count"] = stock_of[upc] + rng.randint(2, 8)
        planted.append({"change": "stock_down", "upc": upc})
    for upc in pick(PLANT["stock_up"], keep=lambda upc: stock_of[upc] >= 4):
        previous.at[index[upc], "stock_count"] = stock_of[upc] - rng.randint(1, 3)
        planted.append({"change": "stock_up", "upc": upc})
    new = pick(PLANT["new_listing"])
    previous = previous[~previous["upc"].isin(new)]
    planted.extend({"change": "new_listing", "upc": upc} for upc in new)

    return previous.reset_index(drop=True), when, planted
