"""Clean Tidewell's exports and build the monthly report: the one command to run.

Usage:
    python clean.py                  # report for the latest month in the data
    python clean.py --month 2026-10  # report for another month

Reads the four exports in data/raw/, writes the tidy tables to output/ and the
report to report/ (index.html and an Excel workbook).
"""

from __future__ import annotations

import argparse
from pathlib import Path

from tidewell import config
from tidewell.metrics import build_report
from tidewell.pipeline import run, write_outputs
from tidewell.report_excel import write_excel
from tidewell.report_html import write_html


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--month", help="report month as YYYY-MM (default: the latest month in the data)")
    parser.add_argument("--raw", type=Path, default=config.RAW_DIR, help="folder with the four exports")
    args = parser.parse_args()

    result = run(args.raw)
    report = build_report(result, args.month)
    tables = write_outputs(result, config.CLEAN_DIR)
    excel = write_excel(result, report, config.REPORT_DIR / f"tidewell-report-{report.month}.xlsx")
    html = write_html(report, config.REPORT_DIR, excel.name)

    q = report.quality
    print(
        f"Cleaned {q['rows_in']:,} rows from 4 exports into {q['records_out']:,} records "
        f"({q['duplicates_removed']} duplicates removed, {q['values_fixed']:,} fixes, "
        f"{q['issues_to_check']} issues to check)."
    )
    print(f"Rows ready to use: {q['ready_before']:.0%} before, {q['ready_after']:.0%} after.")
    print(
        f"{report.month_name}: {report.jobs} jobs, €{report.revenue:,.2f} revenue ex VAT, "
        f"{len(report.unpaid)} unpaid invoices (€{report.unpaid_total:,.2f})."
    )
    for path in [*tables, excel, html]:
        print(f"  wrote {path.relative_to(config.PROJECT_DIR)}")


if __name__ == "__main__":
    main()
