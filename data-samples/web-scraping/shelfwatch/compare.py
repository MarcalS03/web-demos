"""Compare two snapshots and list what changed, matched on UPC.

Change types, in the order the report shows them:

    price_up, price_down        the price moved by at least a penny
    sold_out, back_in_stock     the product went out of stock, or came back
    stock_down, stock_up        still in stock, but the number of copies changed
    new_listing, removed_listing the product appeared or disappeared

A product can have more than one change (a price rise and fewer copies, say), and gets a row for each.
"""

from __future__ import annotations

import pandas as pd

from . import config

CHANGE_LABELS = {
    "price_up": "Price up",
    "price_down": "Price down",
    "sold_out": "Sold out",
    "back_in_stock": "Back in stock",
    "stock_down": "Fewer in stock",
    "stock_up": "More in stock",
    "new_listing": "New listing",
    "removed_listing": "Removed listing",
}
CHANGE_TYPES = list(CHANGE_LABELS)
CHANGE_COLUMNS = [
    "change",
    "upc",
    "title",
    "category",
    "old_value",
    "new_value",
    "change_pct",
    "stock_now",
    "low_stock",
]


def _value(value):
    return None if pd.isna(value) else value


def _pct(old, new) -> float | None:
    if old is None or new is None or old == 0:
        return None
    return round((new - old) / old * 100, 1)


def _is_low(in_stock, stock_count) -> bool:
    return bool(in_stock) and stock_count is not None and stock_count <= config.LOW_STOCK


def compare(previous: pd.DataFrame, current: pd.DataFrame) -> pd.DataFrame:
    """Every change from `previous` to `current`, one row per change."""
    old_rows = {row["upc"]: row for row in previous.to_dict("records") if _value(row["upc"])}
    new_rows = {row["upc"]: row for row in current.to_dict("records") if _value(row["upc"])}
    rows: list[dict] = []

    def add(change: str, row: dict, old_value, new_value, pct=None) -> None:
        stock_now = _value(row.get("stock_count")) if change != "removed_listing" else None
        in_stock = _value(row.get("in_stock")) if change != "removed_listing" else None
        rows.append(
            {
                "change": change,
                "upc": row["upc"],
                "title": row["title"],
                "category": _value(row.get("category")),
                "old_value": old_value,
                "new_value": new_value,
                "change_pct": pct,
                "stock_now": stock_now,
                "low_stock": _is_low(in_stock, stock_now),
            }
        )

    for upc, new in new_rows.items():
        old = old_rows.get(upc)
        if old is None:
            add("new_listing", new, None, _value(new["price_gbp"]))
            continue

        old_price, new_price = _value(old["price_gbp"]), _value(new["price_gbp"])
        if old_price is not None and new_price is not None and abs(new_price - old_price) >= config.PRICE_TOLERANCE:
            kind = "price_up" if new_price > old_price else "price_down"
            add(kind, new, old_price, new_price, _pct(old_price, new_price))

        was_in, now_in = _value(old["in_stock"]), _value(new["in_stock"])
        old_count, new_count = _value(old["stock_count"]), _value(new["stock_count"])
        if was_in is True and now_in is False:
            add("sold_out", new, old_count, 0)
        elif was_in is False and now_in is True:
            add("back_in_stock", new, 0, new_count)
        elif was_in and now_in and old_count is not None and new_count is not None and old_count != new_count:
            kind = "stock_down" if new_count < old_count else "stock_up"
            add(kind, new, old_count, new_count, _pct(old_count, new_count))

    for upc, old in old_rows.items():
        if upc not in new_rows:
            add("removed_listing", old, _value(old["price_gbp"]), None)

    changes = pd.DataFrame(rows, columns=CHANGE_COLUMNS)
    if changes.empty:
        return changes
    order = {kind: number for number, kind in enumerate(CHANGE_TYPES)}
    changes["_order"] = changes["change"].map(order)
    changes["_size"] = changes["change_pct"].abs().fillna(0)
    changes = changes.sort_values(["_order", "_size", "title"], ascending=[True, False, True])
    return changes.drop(columns=["_order", "_size"]).reset_index(drop=True)


def change_counts(changes: pd.DataFrame) -> dict[str, int]:
    counts = changes["change"].value_counts() if not changes.empty else pd.Series(dtype=int)
    return {kind: int(counts.get(kind, 0)) for kind in CHANGE_TYPES}


def highlights(changes: pd.DataFrame, count: int) -> pd.DataFrame:
    """A short mix of changes for a summary: the biggest of each kind in turn, round-robin.

    `changes` is already biggest-first within each kind, so taking one of each kind per round
    gives the biggest price rise, the biggest drop, the first restock and so on, before any
    second item of a kind. The result keeps the report's kind order.
    """
    groups = [group for _, group in changes.groupby("change", sort=False)]
    picked: list[int] = []
    for rank in range(len(changes)):
        for group in groups:
            if rank < len(group) and len(picked) < count:
                picked.append(group.index[rank])
    return changes.loc[sorted(picked)]
