"""Inputs the committed data does not contain: unreadable dates, quiet months, payments with no likely invoice."""

from __future__ import annotations

import csv
import dataclasses
import shutil

import pandas as pd
import pytest
from openpyxl import load_workbook

from tidewell import config
from tidewell.metrics import build_report
from tidewell.pipeline import run, write_outputs
from tidewell.report_excel import write_excel
from tidewell.report_html import render, write_html


def _edit_csv(path, key_col: str, key: str, changes: dict[str, str]) -> None:
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    hits = [r for r in rows if r[key_col] == key]
    assert len(hits) == 1, (path.name, key)
    hits[0].update(changes)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _blank_sheet_dates(path, rows: list[int]) -> None:
    wb = load_workbook(path)
    for row in rows:
        wb.worksheets[0].cell(row=row, column=1).value = "TBC"
    wb.save(path)


@pytest.fixture(scope="module")
def undated(raw_dir, truth, tmp_path_factory):
    """The synthetic exports with a few dates nobody can read."""
    raw = tmp_path_factory.mktemp("undated")
    for name in config.RAW_FILES.values():
        shutil.copy(raw_dir / name, raw / name)
    # A completed job with no date and no job type, whose invoice does not quote its job ID.
    _edit_csv(
        raw / config.RAW_FILES["booking_app"],
        "job_id",
        "TW-2002",
        {"scheduled_start": "TBC", "service_type": "", "notes": ""},
    )
    _edit_csv(raw / config.RAW_FILES["invoices"], "Invoice #", "INV-10172", {"Reference": ""})
    # An unpaid euro invoice and a sterling invoice with no readable date.
    _edit_csv(raw / config.RAW_FILES["invoices"], "Invoice #", "INV-10060", {"Date": "TBC"})
    _edit_csv(raw / config.RAW_FILES["invoices"], "Invoice #", "INV-10109", {"Date": "TBC"})
    # A payment quoting its invoice, and one that has to be matched on amount and name.
    _edit_csv(raw / config.RAW_FILES["bank"], "Details", "CARD PAYMENT INV-10032", {"Date": "TBC"})
    _edit_csv(raw / config.RAW_FILES["bank"], "Details", "TFR E DOYLE", {"Date": "TBC"})
    # Two jobs in the office spreadsheet.
    _blank_sheet_dates(raw / config.RAW_FILES["office_sheet"], [4, 6])
    return run(raw)


def test_unreadable_dates_are_kept_and_flagged(undated):
    job = undated.jobs.set_index("job_ref").loc["TW-2002"]
    assert job["date"] is None
    assert job["status"] == "Completed" and not job["invoiced"]
    invoices = undated.invoices.set_index("invoice_no")
    assert invoices.loc["INV-10060", "date"] is None and invoices.loc["INV-10060", "status"] == "Unpaid"
    assert invoices.loc["INV-10032", "status"] == "Paid"

    checks = undated.log.to_check()
    assert (checks["what"] == "Dates that could not be read").sum() == 7
    details = " ".join(checks["detail"])
    assert "on an unreadable date was completed but never invoiced" in details
    assert "on an unreadable date has no job type" in details
    assert '("TFR E DOYLE") matches no invoice' in details


def test_sterling_invoice_with_no_date_is_not_counted_as_euro(undated):
    inv = undated.invoices.set_index("invoice_no").loc["INV-10109"]
    assert inv["currency"] == "GBP"
    assert pd.isna(inv["gross_eur"]) and pd.isna(inv["net_eur"])


def test_reports_build_with_unreadable_dates(undated, tmp_path):
    report = build_report(undated, "2026-11")
    unpaid = report.unpaid.set_index("invoice_no")
    assert unpaid.loc[["INV-10060", "INV-10109"], "bucket"].tolist() == ["Date unknown", "Date unknown"]
    assert report.ageing["invoices"].sum() == len(report.unpaid) - 2
    assert report.unpaid_total == pytest.approx(
        report.ageing["amount"].sum() + unpaid.loc["INV-10060", "owed_eur"], abs=0.01
    )

    html = render(report, "report.xlsx")
    assert "2 unpaid invoices have no readable date, so the ages above leave them out." in html
    undated_rows = report.unpaid[report.unpaid["bucket"] == "Date unknown"]
    rows = render(dataclasses.replace(report, unpaid=undated_rows), "report.xlsx")
    assert rows.count(">Date unknown<") == 2 and ">Unreadable<" in rows and ">-<" in rows
    assert "Not yet due</td>" not in rows

    path = write_excel(undated, report, tmp_path / "report.xlsx")
    sheet = pd.read_excel(path, sheet_name="Unpaid invoices", header=3).set_index("Invoice")
    for number in ("INV-10060", "INV-10109"):
        assert sheet.loc[number, "Status"] == "Date unknown"
        assert pd.isna(sheet.loc[number, "Days overdue"])
    write_outputs(undated, tmp_path / "output")


def test_undated_sterling_is_reported_beside_the_euro_total_and_flagged(undated, tmp_path):
    report = build_report(undated, "2026-11")
    gross = undated.invoices.set_index("invoice_no").loc["INV-10109", "gross"]
    euro_only = report.unpaid.loc[report.unpaid["invoice_no"] != "INV-10109", "owed_eur"].sum()
    assert report.unpaid_total == pytest.approx(euro_only, abs=0.01)
    assert (report.unpaid_unconverted_count, report.unpaid_unconverted_gbp) == (1, pytest.approx(gross))
    note = f"£{gross:,.2f} on 1 invoice with no readable date"

    html = render(report, "report.xlsx")
    assert f"overdue, plus {note}" in html
    assert f"The euro total does not include {note}, as sterling cannot be converted without a date." in html

    path = write_excel(undated, report, tmp_path / "report.xlsx")
    summary = pd.read_excel(path, sheet_name="Summary", header=None)
    assert summary.isin([f"{len(report.unpaid)} unpaid invoices, plus {note}"]).any().any()
    unpaid = pd.read_excel(path, sheet_name="Unpaid invoices", header=None)
    assert unpaid.iloc[:3, 0].astype(str).str.contains(f"The euro total does not include {note}").any()

    label = "Sterling invoices with no readable date: not in the euro total"
    checks = undated.log.to_check()
    assert checks.loc[checks["what"] == label, "record"].tolist() == ["INV-10109"]
    issues = pd.read_excel(path, sheet_name="Issues to check", header=3)
    assert issues.loc[issues["What"] == label, "Record"].tolist() == ["INV-10109"]
    review = report.quality["review_table"]
    assert review.loc[review["what"] == label, "count"].tolist() == [1]


def test_repeat_customer_with_no_counted_invoice_counts_as_no_revenue(result):
    full = build_report(result, "2026-11")
    names = result.customers.set_index("name")["customer_id"]
    customer = names[full.top_repeat.iloc[0]["name"]]
    invoices = result.invoices.copy()
    invoices.loc[invoices["customer_id"] == customer, "held_for_review"] = True
    report = build_report(dataclasses.replace(result, invoices=invoices), "2026-11")

    assert 0 < report.repeat_revenue_share < full.repeat_revenue_share
    top = report.top_repeat.set_index("name")["revenue"]
    assert top.get(full.top_repeat.iloc[0]["name"], 0) == 0


def test_month_with_no_jobs_reports_zeros(result, tmp_path):
    report = build_report(result, "2026-12")
    assert report.jobs == 0 and report.customers_served == 0 and report.returning_share == 0
    excel = write_excel(result, report, tmp_path / "report.xlsx")
    html = write_html(report, tmp_path, excel.name).read_text(encoding="utf-8")
    assert "0 of 0 had used you before" in html
    summary = load_workbook(excel)["Summary"]
    assert summary["E5"].value == 0 and summary["E6"].value == "0 of 0 customers"


@pytest.mark.parametrize("month", ["2026-06", "2026-11", "2026-12"])
def test_both_reports_build_for_any_month_with_unreadable_dates(undated, tmp_path, month):
    report = build_report(undated, month)
    excel = write_excel(undated, report, tmp_path / "report.xlsx")
    html = write_html(report, tmp_path, excel.name).read_text(encoding="utf-8")
    assert report.month_name in html
    assert load_workbook(excel)["Summary"]["A1"].value.endswith(report.month_name)


def _leak_sentence(report, details: list[str]) -> str:
    unmatched = pd.DataFrame({"what": "Bank payments that match no invoice", "detail": details})
    html = render(dataclasses.replace(report, unmatched_payments=unmatched), "report.xlsx")
    start = html.index("match no invoice.</b>") if len(details) > 1 else html.index("matches no invoice.</b>")
    return html[html.rindex("<li>", 0, start) : html.index("</li>", start)]


HINTED = "EUR 5.00 matches no invoice. Possibly INV-1 (same amount, still unpaid)."
UNHINTED = "EUR 7.00 matches no invoice."


@pytest.mark.parametrize(
    ("details", "expected"),
    [
        ([HINTED] * 2, "2 bank payments match no invoice.</b> Each has a likely invoice"),
        ([HINTED], "1 bank payment matches no invoice.</b> It has a likely invoice"),
        ([HINTED, UNHINTED], "1 has a likely invoice listed; the other 1 needs checking"),
        ([HINTED, HINTED, UNHINTED], "2 have a likely invoice listed; the other 1 needs checking"),
        ([HINTED, UNHINTED, UNHINTED], "1 has a likely invoice listed; the other 2 need checking"),
        ([UNHINTED] * 2, "None has an open invoice for the same amount, so each needs"),
        ([UNHINTED], "It has no open invoice for the same amount, so it needs"),
    ],
)
def test_leak_text_only_claims_likely_invoices_that_exist(result, details, expected):
    assert expected in _leak_sentence(build_report(result, "2026-11"), details)


def test_unlinked_sterling_invoice_with_no_date_shows_its_sterling_amount(undated):
    checks = undated.log.to_check()
    detail = checks.loc[checks["record"] == "INV-10109", "detail"]
    unlinked = [d for d in detail if "no matching job found" in d]
    assert unlinked, "INV-10109 should be flagged as matching no job"
    assert "nan" not in unlinked[0]
    gross = undated.invoices.set_index("invoice_no").loc["INV-10109", "gross"]
    assert f"£{gross:,.2f}" in unlinked[0]
