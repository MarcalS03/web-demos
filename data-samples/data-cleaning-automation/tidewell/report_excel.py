"""The monthly report as an Excel workbook, the file a small business actually opens.

Sheets: Summary (key numbers and native Excel charts), Data quality, Unpaid
invoices, Issues to check (with a "Done?" column for the office), and the clean
Jobs, Invoices, Payments and Customers tables, each filterable with a frozen header.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from . import config
from .metrics import Report, unconverted_note
from .pipeline import Result, tidy_tables
from .xlsx import make_reproducible

NAVY = "0B2545"
NAVY_2 = "13315C"
ORANGE = "CC4A0A"
MIST = "E7EEF8"
LINE = "E1E6EE"
EUR_FORMAT = "€#,##0.00;-€#,##0.00"
EUR_WHOLE = "€#,##0;-€#,##0"
DATE_FORMAT = "DD/MM/YYYY"

TITLE = Font(name="Calibri", size=18, bold=True, color=NAVY)
SUBTITLE = Font(name="Calibri", size=11, color="5A6B85")
HEADER = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor=NAVY_2)
LABEL = Font(name="Calibri", size=10, bold=True, color="5A6B85")
BIG = Font(name="Calibri", size=20, bold=True, color=NAVY)
SECTION = Font(name="Calibri", size=13, bold=True, color=NAVY)
THIN = Border(bottom=Side(style="thin", color=LINE))


def _title(ws, title: str, subtitle: str) -> None:
    ws["A1"] = title
    ws["A1"].font = TITLE
    ws["A2"] = subtitle
    ws["A2"].font = SUBTITLE
    ws.sheet_view.showGridLines = False


def _write_table(
    ws,
    df: pd.DataFrame,
    start_row: int,
    formats: dict[str, str] | None = None,
    widths: dict[str, int] | None = None,
    filter_and_freeze: bool = True,
) -> int:
    """Write a DataFrame as a styled table; returns the last row used."""
    formats, widths = formats or {}, widths or {}
    for c, name in enumerate(df.columns, start=1):
        cell = ws.cell(row=start_row, column=c, value=name)
        cell.font, cell.fill = HEADER, HEADER_FILL
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(c)].width = widths.get(name, max(12, min(40, len(name) + 4)))
    for r, values in enumerate(df.itertuples(index=False), start=start_row + 1):
        for c, (name, value) in enumerate(zip(df.columns, values, strict=True), start=1):
            if value is None or (isinstance(value, float) and pd.isna(value)) or value is pd.NA:
                value = None
            cell = ws.cell(row=r, column=c, value=value)
            cell.border = THIN
            if name in formats:
                cell.number_format = formats[name]
            elif hasattr(value, "year") and not isinstance(value, datetime):
                cell.number_format = DATE_FORMAT
    last = start_row + len(df)
    if filter_and_freeze:
        ws.freeze_panes = ws.cell(row=start_row + 1, column=1)
        ws.auto_filter.ref = f"A{start_row}:{get_column_letter(len(df.columns))}{max(last, start_row + 1)}"
    return last


def _kpi(ws, col: int, label: str, value, fmt: str | None, note: str) -> None:
    letter = get_column_letter(col)
    ws[f"{letter}4"] = label
    ws[f"{letter}4"].font = LABEL
    ws[f"{letter}5"] = value
    ws[f"{letter}5"].font = BIG
    if fmt:
        ws[f"{letter}5"].number_format = fmt
    ws[f"{letter}6"] = note
    ws[f"{letter}6"].font = SUBTITLE


def _bar_chart(title: str, data_ref, cats_ref, y_title: str, money: bool, horizontal: bool = False) -> BarChart:
    chart = BarChart()
    chart.type = "bar" if horizontal else "col"
    chart.title = title
    chart.style = 10
    chart.legend = None
    chart.y_axis.title = y_title
    chart.y_axis.majorGridlines = None if horizontal else chart.y_axis.majorGridlines
    chart.y_axis.numFmt = EUR_WHOLE if money else "0"
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats_ref)
    series = chart.series[0]
    series.graphicalProperties.solidFill = NAVY_2
    series.graphicalProperties.line.solidFill = NAVY_2
    series.dLbls = DataLabelList()
    series.dLbls.showVal = True
    series.dLbls.numFmt = EUR_WHOLE if money else "0"
    chart.gapWidth = 80
    chart.height, chart.width = 7.5, 15
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    if horizontal:
        chart.x_axis.scaling.orientation = "maxMin"  # biggest first, at the top
    return chart


def summary_sheet(wb: Workbook, report: Report) -> None:
    ws = wb.active
    ws.title = "Summary"
    _title(
        ws,
        f"{config.BUSINESS_NAME}: monthly report, {report.month_name}",
        f"Built automatically from 4 exports on {report.export_date:%d/%m/%Y}. "
        "Demo with synthetic data: the business and its customers are fictional.",
    )
    for col in "ABCDEF":
        ws.column_dimensions[col].width = 24
    _kpi(ws, 1, "Jobs completed", report.jobs, "0", f"{report.jobs_previous} in {report.previous_name.split()[0]}")
    _kpi(
        ws,
        2,
        "Revenue (ex VAT)",
        report.revenue,
        EUR_WHOLE,
        f"€{report.revenue_previous:,.0f} in {report.previous_name.split()[0]}",
    )
    _kpi(ws, 3, "Average invoice", report.average_invoice, EUR_FORMAT, f"{report.invoices_issued} invoices issued")
    count = len(report.unpaid)
    owed_note = f"{count} unpaid invoice{'s' if count != 1 else ''}"
    if report.unpaid_unconverted_count:
        owed_note += f", plus {unconverted_note(report)}"
    _kpi(ws, 4, "Owed to you (incl. VAT)", report.unpaid_total, EUR_WHOLE, owed_note)
    _kpi(
        ws,
        5,
        "Returning customers",
        report.returning_customers / report.customers_served,
        "0%",
        f"{report.returning_customers} of {report.customers_served} customers",
    )

    # Chart data tables, side by side under the key numbers.
    ws["A9"] = "Jobs and revenue each week"
    ws["A9"].font = SECTION
    weeks = pd.DataFrame(
        {
            "Week": [w.label for w in report.weeks],
            "Jobs completed": [w.jobs for w in report.weeks],
            "Revenue (ex VAT)": [w.revenue for w in report.weeks],
        }
    )
    week_end = _write_table(ws, weeks, 10, {"Revenue (ex VAT)": EUR_FORMAT}, filter_and_freeze=False)

    # Each block gets its own 16-row band, so a chart never overlaps the next block.
    month_start = 26
    ws[f"A{month_start - 1}"] = "Jobs and revenue each month"
    ws[f"A{month_start - 1}"].font = SECTION
    months = report.months.rename(columns={"label": "Month", "jobs": "Jobs completed", "revenue": "Revenue (ex VAT)"})
    months = months[["Month", "Jobs completed", "Revenue (ex VAT)"]]
    month_end = _write_table(ws, months, month_start, {"Revenue (ex VAT)": EUR_FORMAT}, filter_and_freeze=False)

    type_start = 42
    ws[f"A{type_start - 1}"] = f"Job types, {report.month_name}"
    ws[f"A{type_start - 1}"].font = SECTION
    types = report.job_types.rename(columns={"job_type": "Job type", "jobs": "Jobs", "revenue": "Revenue (ex VAT)"})
    type_end = _write_table(ws, types, type_start, {"Revenue (ex VAT)": EUR_FORMAT}, filter_and_freeze=False)

    ws.add_chart(
        _bar_chart(
            "Jobs completed each week",
            Reference(ws, min_col=2, min_row=10, max_row=week_end),
            Reference(ws, min_col=1, min_row=11, max_row=week_end),
            "Jobs",
            False,
        ),
        "E9",
    )
    ws.add_chart(
        _bar_chart(
            "Revenue each month (ex VAT)",
            Reference(ws, min_col=3, min_row=month_start, max_row=month_end),
            Reference(ws, min_col=1, min_row=month_start + 1, max_row=month_end),
            "Revenue",
            True,
        ),
        f"E{month_start - 1}",
    )
    ws.add_chart(
        _bar_chart(
            f"Revenue by job type, {report.month_name}",
            Reference(ws, min_col=3, min_row=type_start, max_row=type_end),
            Reference(ws, min_col=1, min_row=type_start + 1, max_row=type_end),
            "Revenue",
            True,
            horizontal=True,
        ),
        f"E{type_start - 1}",
    )
    ws.column_dimensions["A"].width = 30


def quality_sheet(wb: Workbook, report: Report) -> None:
    ws = wb.create_sheet("Data quality")
    q = report.quality
    _title(ws, "Data clean-up: before and after", "What the pipeline fixed, and what it left for a person to decide.")
    ws.column_dimensions["A"].width = 58
    ws.column_dimensions["B"].width = 16
    rows = [
        ("Rows ready to use as exported", q["ready_before"], "0%"),
        ("Records ready to use after cleaning", q["ready_after"], "0%"),
        ("Rows in (all four exports)", q["rows_in"], "#,##0"),
        ("Clean records out", q["records_out"], "#,##0"),
        ("Duplicate rows removed", q["duplicates_removed"], "0"),
        ("Title, separator and blank rows removed", q["junk_rows_removed"], "0"),
        ("Fixes made", q["values_fixed"], "#,##0"),
        ("Name spellings", q["customer_spellings"], "0"),
        ("Real customers they belong to", q["customers"], "0"),
        ("Things to check", q["issues_to_check"], "0"),
    ]
    for i, (label, value, fmt) in enumerate(rows, start=4):
        ws[f"A{i}"] = label
        ws[f"B{i}"] = value
        ws[f"B{i}"].number_format = fmt
        ws[f"A{i}"].border = ws[f"B{i}"].border = THIN
    for cell in ("B4", "B5"):
        ws[cell].font = Font(bold=True, size=14, color=NAVY)
    start = 4 + len(rows) + 2
    ws[f"A{start - 1}"] = "Fixed automatically"
    ws[f"A{start - 1}"].font = SECTION
    fixed = q["fixed_table"].rename(columns={"what": "Fix", "count": "Count"})
    end = _write_table(ws, fixed, start, widths={"Fix": 58, "Count": 16}, filter_and_freeze=False)
    start = end + 3
    ws[f"A{start - 1}"] = "Left for a person to check"
    ws[f"A{start - 1}"].font = SECTION
    review = q["review_table"].rename(columns={"what": "What", "count": "Count"})
    end = _write_table(ws, review, start, widths={"What": 58, "Count": 16}, filter_and_freeze=False)
    start = end + 3
    ws[f"A{start - 1}"] = "Rows in each export"
    ws[f"A{start - 1}"].font = SECTION
    sources = pd.DataFrame(list(q["rows_in_by_source"].items()), columns=["Export", "Rows"])
    _write_table(ws, sources, start, widths={"Export": 58, "Rows": 16}, filter_and_freeze=False)


def unpaid_sheet(wb: Workbook, report: Report) -> None:
    ws = wb.create_sheet("Unpaid invoices")
    _title(
        ws,
        "Who still owes you",
        f"Unpaid invoices on {report.export_date:%d/%m/%Y}, most overdue first. "
        f"Amounts include VAT. Payment terms: {config.PAYMENT_TERMS_DAYS} days."
        + (
            f" The euro total does not include {unconverted_note(report)}, "
            "as sterling cannot be converted without a date."
            if report.unpaid_unconverted_count
            else ""
        ),
    )
    df = report.unpaid[
        [
            "invoice_no",
            "customer",
            "description",
            "date",
            "due_date",
            "days_overdue",
            "bucket",
            "currency",
            "gross",
            "owed_eur",
        ]
    ].rename(
        columns={
            "invoice_no": "Invoice",
            "customer": "Customer",
            "description": "Work",
            "date": "Issued",
            "due_date": "Due",
            "days_overdue": "Days overdue",
            "bucket": "Status",
            "currency": "Currency",
            "gross": "Invoice total",
            "owed_eur": "Owed (EUR)",
        }
    )
    df["Days overdue"] = df["Days overdue"].astype("Int64")
    _write_table(
        ws, df, 4, {"Invoice total": "#,##0.00", "Owed (EUR)": EUR_FORMAT}, {"Customer": 26, "Work": 30, "Status": 22}
    )


def issues_sheet(wb: Workbook, result: Result) -> None:
    ws = wb.create_sheet("Issues to check")
    _title(
        ws,
        "Issues to check",
        "Problems the pipeline found but cannot decide. Tick Done when sorted; "
        "the row number points at the original export.",
    )
    df = result.log.to_check().rename(
        columns={"what": "What", "source": "Export", "row": "Row", "record": "Record", "detail": "Detail"}
    )
    df["Done?"] = ""
    last = _write_table(ws, df, 4, widths={"What": 40, "Export": 20, "Row": 8, "Record": 20, "Detail": 90, "Done?": 9})
    for r in range(5, last + 1):
        ws.cell(row=r, column=5).alignment = Alignment(wrap_text=True, vertical="top")
    done = DataValidation(type="list", formula1='"Yes,No"', allow_blank=True)
    ws.add_data_validation(done)
    done.add(f"F5:F{max(last, 5)}")


def data_sheets(wb: Workbook, result: Result) -> None:
    tables = tidy_tables(result)
    specs = [
        ("Jobs", tables["jobs"], {}, {"customer": 26, "street": 26, "job_type": 28}),
        (
            "Invoices",
            tables["invoices"],
            {c: "#,##0.00" for c in ("net", "vat", "gross")} | {"net_eur": EUR_FORMAT, "gross_eur": EUR_FORMAT},
            {"contact": 24, "description": 30, "job_type": 28},
        ),
        ("Payments", tables["payments"], {"amount": "#,##0.00"}, {"details": 40, "kind": 22, "match_method": 28}),
        ("Customers", tables["customers"], {}, {"name": 28, "street": 26}),
    ]
    for name, df, formats, widths in specs:
        ws = wb.create_sheet(name)
        df = df.copy()
        for col in df.columns:
            if df[col].dtype == bool:
                df[col] = df[col].map({True: "Yes", False: "No"})
        _write_table(ws, df, 1, formats, widths)


def write_excel(result: Result, report: Report, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    summary_sheet(wb, report)
    quality_sheet(wb, report)
    unpaid_sheet(wb, report)
    issues_sheet(wb, result)
    data_sheets(wb, result)
    when = datetime(report.export_date.year, report.export_date.month, report.export_date.day, 9, 0, 0)
    wb.properties.creator = "Tidewell data pipeline"
    wb.properties.title = f"Tidewell monthly report, {report.month_name}"
    wb.save(path)
    make_reproducible(path, when)
    return path
