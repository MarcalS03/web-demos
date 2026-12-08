"""Scrape the catalogue, compare with the last run and build the reports: the one command to run.

Usage:
    python scrape.py                      # full polite crawl (about 1,050 pages), then the reports
    python scrape.py --rebuild            # rebuild the reports from the latest snapshot, no network
    python scrape.py --limit 40           # quick trial run: 40 products into output-trial/

A full run saves today's snapshot in snapshots/, compares it with the newest older one
(or --compare-with FILE) and writes output/ (products.csv, changes.csv, issues.csv,
run_log.json and the Excel workbook) and the summary page index.html.

If any catalogue or product page fails (after retries), a full run stops before writing
anything, so a partial crawl never becomes a snapshot or reports missing products as
removed. It names the failed pages; re-running with the same --cache fetches only those.
Pages robots.txt forbids are listed in issues.csv but do not stop the run.

A trial run (--limit or --max-pages) saves no snapshot, compares with nothing (unless
--compare-with is given), never rewrites index.html, and writes to output-trial/ unless
--out is given.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd

from shelfwatch import config
from shelfwatch.compare import CHANGE_COLUMNS, compare
from shelfwatch.crawl import ISSUE_COLUMNS, crawl
from shelfwatch.fetch import Fetcher, RobotsUnavailable
from shelfwatch.report_excel import write_excel
from shelfwatch.report_html import write_html
from shelfwatch.store import (
    latest_real_snapshot,
    previous_snapshot,
    read_products,
    save_snapshot,
    snapshot_date,
    write_products,
)
from shelfwatch.summary import summarise


def build_outputs(
    products: pd.DataFrame,
    issues: pd.DataFrame,
    log: dict,
    run_date: date,
    previous_path: Path | None,
    out: Path,
    page: Path | None,
) -> list[Path]:
    """Compare with the previous snapshot and write every output. Returns the paths written."""
    if previous_path is not None:
        changes = compare(read_products(previous_path), products)
    else:
        changes = pd.DataFrame(columns=CHANGE_COLUMNS)
    summary = summarise(
        products,
        changes,
        log,
        issues,
        run_date,
        previous_date=snapshot_date(previous_path) if previous_path else None,
        previous_simulated=previous_path is not None and "simulated" in previous_path.name,
    )
    out.mkdir(parents=True, exist_ok=True)
    written = [write_products(products, out / "products.csv")]
    changes.to_csv(out / "changes.csv", index=False, float_format="%.2f", lineterminator="\n")
    issues.to_csv(out / "issues.csv", index=False, lineterminator="\n")
    (out / "run_log.json").write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    written += [out / "changes.csv", out / "issues.csv", out / "run_log.json"]
    for old in out.glob("competitor-prices-*.xlsx"):
        old.unlink()  # one workbook per output folder: the snapshots keep the history
    excel = write_excel(products, summary, out / f"competitor-prices-{run_date.isoformat()}.xlsx")
    written.append(excel)
    if page is not None:
        # The page sits next to the output folder and links to its files.
        written.append(
            write_html(summary, page, excel.name, out.resolve().relative_to(page.parent.resolve()).as_posix())
        )

    print(
        f"{summary.products:,} products in {summary.categories} categories; "
        f"{summary.price_changes} price changes, {summary.stock_changes} stock changes, "
        f"{summary.counts['new_listing']} new and {summary.counts['removed_listing']} removed listings."
    )
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rebuild", action="store_true", help="rebuild the reports from the latest snapshot")
    parser.add_argument("--delay", type=float, default=config.DEFAULT_DELAY, help="seconds between requests")
    parser.add_argument("--cache", type=Path, help="folder to keep fetched pages in, so re-runs send no requests")
    parser.add_argument("--limit", type=int, help="trial run: stop after this many products")
    parser.add_argument("--max-pages", type=int, help="trial run: stop after this many catalogue pages")
    parser.add_argument("--compare-with", type=Path, help="snapshot to compare with (default: the newest older one)")
    parser.add_argument("--out", type=Path, help="output folder (default: output/, or output-trial/ for a trial)")
    parser.add_argument("--snapshots", type=Path, default=config.SNAPSHOT_DIR, help="snapshot folder")
    args = parser.parse_args()

    trial = args.limit is not None or args.max_pages is not None
    if args.out is None:
        args.out = config.TRIAL_OUTPUT_DIR if trial else config.OUTPUT_DIR
    # The summary page is only rewritten for the real output folder, never for a trial.
    page = config.PROJECT_DIR / "index.html" if not trial and args.out.resolve() == config.OUTPUT_DIR else None

    if args.rebuild:
        current = latest_real_snapshot(args.snapshots)
        run_date = snapshot_date(current)
        products = read_products(current)
        log = json.loads((args.out / "run_log.json").read_text(encoding="utf-8"))
        issues = pd.read_csv(args.out / "issues.csv", dtype=str, keep_default_na=False)
        issues = issues.reindex(columns=ISSUE_COLUMNS)
        print(f"Rebuilding from {current.name} (no network).")
    else:
        fetcher = Fetcher(delay=args.delay, cache_dir=args.cache)
        try:
            result = crawl(fetcher, max_pages=args.max_pages, limit=args.limit, progress=print)
        except RobotsUnavailable as error:
            raise SystemExit(f"Stopped: {error}") from error
        products, issues, log = result.products, result.issues, result.log
        if products.empty:
            # Never replace good outputs or the tracker history with an empty run.
            raise SystemExit(
                f"Stopped: no products were scraped ({log['pages_failed']} pages failed). Nothing written."
            )
        failed = [issue["url"] for issue in issues.to_dict("records") if issue["kind"] == "page failed"]
        if failed and not trial:
            # A partial crawl would report every missing product as removed, now and again next run.
            raise SystemExit(
                f"Stopped: {len(failed)} pages failed, so nothing was written. "
                "Re-run with the same --cache to fetch only these:\n  " + "\n  ".join(failed)
            )
        run_date = datetime.now(UTC).date()
        if not trial:
            save_snapshot(products, args.snapshots, run_date)

    if args.compare_with is not None:
        previous = args.compare_with
    elif trial:
        previous = None  # a partial crawl would look like hundreds of removed listings
    else:
        previous = previous_snapshot(args.snapshots, run_date)

    for path in build_outputs(products, issues, log, run_date, previous, args.out, page):
        print(f"  wrote {path}")


if __name__ == "__main__":
    main()
