"""Reading and writing the product CSVs and the dated snapshots the tracker compares.

A snapshot is products.csv saved as snapshots/YYYY-MM-DD.csv. A name may carry a suffix
after the date (2026-12-01-simulated.csv), so a simulated snapshot is obvious from its name.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pandas as pd

from . import config
from .crawl import products_frame

_DATED = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:-[\w-]+)?\.csv$")


def write_products(df: pd.DataFrame, path: Path) -> Path:
    """Write products as CSV, with in_stock as yes/no so it reads well in Excel."""
    out = df[config.PRODUCT_COLUMNS].copy()
    out["in_stock"] = out["in_stock"].map({True: "yes", False: "no"})
    path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(path, index=False, float_format="%.2f", lineterminator="\n")
    return path


def read_products(path: Path) -> pd.DataFrame:
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    records = []
    for row in raw.to_dict("records"):
        record = {column: (row.get(column) or None) for column in config.PRODUCT_COLUMNS}
        record["in_stock"] = {"yes": True, "no": False}.get(record["in_stock"] or "")
        records.append(record)
    return products_frame(records)


def snapshot_date(path: Path) -> date | None:
    match = _DATED.match(path.name)
    return date.fromisoformat(match.group(1)) if match else None


def save_snapshot(df: pd.DataFrame, folder: Path, when: date) -> Path:
    return write_products(df, folder / f"{when.isoformat()}.csv")


def previous_snapshot(folder: Path, before: date) -> Path | None:
    """The newest snapshot in folder dated strictly before `before`."""
    dated = [(snapshot_date(path), path) for path in folder.glob("*.csv")]
    older = [(when, path) for when, path in dated if when is not None and when < before]
    return max(older)[1] if older else None


def latest_real_snapshot(folder: Path) -> Path:
    """The newest snapshot that is not simulated. Raises SystemExit if there is none."""
    real = [path for path in folder.glob("*.csv") if snapshot_date(path) and "simulated" not in path.name]
    if not real:
        raise SystemExit(f"No snapshot in {folder}: run a full scrape first.")
    return max(real, key=lambda path: (snapshot_date(path), path.name))
