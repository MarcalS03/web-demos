"""Make the simulated "last week" snapshot that the committed demo compares against.

Usage:
    python make_baseline.py   # writes snapshots/<date a week earlier>-simulated.csv
    python scrape.py --rebuild

Books to Scrape never changes, so a real second run would find nothing to report. This
copies the latest real snapshot and plants a known, seeded set of price and stock
differences (see shelfwatch/simulate.py). The file name says "simulated", and so do the
workbook and the summary page.
"""

from __future__ import annotations

from shelfwatch import config
from shelfwatch.simulate import simulate_previous
from shelfwatch.store import latest_real_snapshot, read_products, write_products


def main() -> None:
    current_path = latest_real_snapshot(config.SNAPSHOT_DIR)
    previous, when, planted = simulate_previous(read_products(current_path))
    for old in config.SNAPSHOT_DIR.glob("*-simulated.csv"):
        old.unlink()
    path = write_products(previous, config.SNAPSHOT_DIR / f"{when.isoformat()}-simulated.csv")
    print(f"Planted {len(planted)} changes against {current_path.name}; wrote {path.relative_to(config.PROJECT_DIR)}")


if __name__ == "__main__":
    main()
