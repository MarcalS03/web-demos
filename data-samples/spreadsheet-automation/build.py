"""Rebuild the sample: the job tracker workbook, the Apps Script test fixture and the web preview data.

Usage (from this folder, inside a virtual environment with requirements.txt installed):

    python build.py           # build everything
    python build.py --check   # also recalculate the workbook's formulas and compare (about a minute)

Outputs:
    tidewell-job-tracker.xlsx                  the deliverable: live formulas, dropdowns, colours
    apps-script/tests/fixtures/autumn-2026.json  jobs + expected weekly figures for the Node tests
    preview/data.js                            jobs for the web preview (index.html)
"""

from __future__ import annotations

import argparse
from pathlib import Path

from tracker.business import DEFAULT_REPORT_WEEK, STORY_TODAY
from tracker.export import write_fixture, write_preview_data
from tracker.generate import SEED, generate_jobs
from tracker.reference import summarise_week
from tracker.workbook import build_workbook

HERE = Path(__file__).resolve().parent
WORKBOOK = HERE / "tidewell-job-tracker.xlsx"
FIXTURE = HERE / "apps-script" / "tests" / "fixtures" / "autumn-2026.json"
PREVIEW_DATA = HERE / "preview" / "data.js"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="recalculate the workbook headlessly and compare")
    args = parser.parse_args()

    jobs = generate_jobs(SEED)
    build_workbook(WORKBOOK, jobs)
    write_fixture(FIXTURE, jobs)
    write_preview_data(PREVIEW_DATA, jobs, WORKBOOK)

    s = summarise_week(jobs, DEFAULT_REPORT_WEEK, STORY_TODAY)
    k = s["kpis"]
    print(f"Jobs in the log:     {len(jobs)}")
    print(
        f"Week of {DEFAULT_REPORT_WEEK:%d %b %Y}: {k['jobs_done']} jobs, {k['hours']:g} hours, "
        f"€{k['net']:,.2f} net, €{k['overdue']:,.2f} overdue, {k['to_invoice']} to invoice"
    )
    print(f"Wrote {WORKBOOK.name}, {FIXTURE.relative_to(HERE)} and {PREVIEW_DATA.relative_to(HERE)}")

    if args.check:
        from tracker.evaluate import Recalculated

        book = Recalculated(WORKBOOK)
        mismatches = book.compare_week(jobs, DEFAULT_REPORT_WEEK)
        if mismatches:
            raise SystemExit("Formulas and reference disagree:\n  " + "\n  ".join(mismatches))
        print("Formula check:       every report and Jobs cell matches the Python reference")


if __name__ == "__main__":
    main()
