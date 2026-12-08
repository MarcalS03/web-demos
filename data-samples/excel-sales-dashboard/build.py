"""Rebuild the whole sample: raw exports, cleaning, checks, workbook and web preview data.

Usage (from this folder, inside a virtual environment with requirements.txt installed):

    python build.py

Outputs:
    data/raw/saltmarsh-till-2025-MM.csv   the twelve messy till exports
    saltmarsh-sales-dashboard-2025.xlsx   the workbook
    preview/data.js                       the numbers the web preview (index.html) draws
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "src"))

from analysis import findings, mess_impact, summarise  # noqa: E402
from clean import clean_directory, read_export  # noqa: E402
from generate import SEED, generate_sales, make_exports  # noqa: E402
from preview import write_preview_data  # noqa: E402
from workbook import build_workbook  # noqa: E402

RAW_DIR = HERE / "data" / "raw"
WORKBOOK = HERE / "saltmarsh-sales-dashboard-2025.xlsx"
PREVIEW_DATA = HERE / "preview" / "data.js"


def write_exports(files: dict[str, list[list[str]]]) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for name, rows in files.items():
        with (RAW_DIR / name).open("w", newline="", encoding="utf-8") as fh:
            csv.writer(fh, lineterminator="\n").writerows(rows)


def run_checks(truth, clean, log, s) -> list[tuple[str, bool]]:
    expected = truth.sort_values(["timestamp", "receipt", "item"], kind="stable").reset_index(drop=True)
    cols = ["receipt", "timestamp", "item", "qty", "unit_price", "line_total", "payment", "till"]
    net = s.kpis["net_sales"]
    orders = s.kpis["orders"]
    c = log.counts
    removed = sum(c.get(k, 0) for k in ("Blank rows removed", "TOTAL footer rows removed", "Till test lines removed",
                                         "Duplicate rows removed (overlapping exports and till sync glitches)"))

    def close(a, b) -> bool:
        return abs(a - b) < 0.01

    checks = [
        ("Clean data matches the generator's ground truth, row for row", clean[cols].reset_index(drop=True).equals(expected[cols])),
        ("Rows read = clean rows + blank, footer, test and duplicate rows removed", c["Raw rows read"] - removed == c["Clean rows"]),
        ("Every line total equals quantity x unit price", bool(((clean["qty"] * clean["unit_price"] - clean["line_total"]).abs() < 0.005).all())),
        ("Monthly sales add up to net sales", close(s.monthly["net_sales"].sum(), net)),
        ("Weekday sales add up to net sales", close(s.weekday["net_sales"].sum(), net)),
        ("Product sales add up to net sales", close(s.products["net_sales"].sum(), net)),
        ("Menu sales add up to net sales", close(s.categories["net_sales"].sum(), net)),
        ("Daytime and supper sales add up to net sales", close(s.dayparts["net_sales"].sum(), net)),
        ("Order counts agree across the month, weekday and hour tables",
         s.monthly["orders"].sum() == s.weekday["orders"].sum() == s.hourly["orders"].sum() == orders),
        ("Net sales = gross sales - refunds", close(s.kpis["gross_sales"] - s.kpis["refunds"], net)),
    ]
    failed = [name for name, ok in checks if not ok]
    if failed:
        raise SystemExit("Checks failed:\n  " + "\n  ".join(failed))
    return checks


def main() -> None:
    truth = generate_sales(SEED)
    write_exports(make_exports(truth, SEED))
    clean, log = clean_directory(RAW_DIR)
    files = {p.name: read_export(p) for p in sorted(RAW_DIR.glob("*.csv"))}
    s = summarise(clean)
    impact = mess_impact(files, clean)
    found = findings(s, clean, impact)
    checks = run_checks(truth, clean, log, s)
    build_workbook(WORKBOOK, files, clean, log, s, found, impact, checks)
    write_preview_data(PREVIEW_DATA, s, found, log.counts, impact, files, log.row_issues)
    print(f"Raw rows read:   {log.counts['Raw rows read']:,}")
    print(f"Clean rows:      {log.counts['Clean rows']:,}")
    print(f"Net sales:       €{s.kpis['net_sales']:,.2f}")
    print(f"Checks passed:   {len(checks)}/{len(checks)}")
    print(f"Wrote {WORKBOOK.name} and {PREVIEW_DATA.relative_to(HERE)}")


if __name__ == "__main__":
    main()
