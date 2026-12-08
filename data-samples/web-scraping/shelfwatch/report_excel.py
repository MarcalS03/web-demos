"""The workbook the buyer opens: Summary, Products, Changes, Categories and Run log.

Every table has a frozen, filterable header and proper number formats; the Summary sheet
has native Excel charts, and low stock, price rises and price drops are coloured with
conditional formatting so they still colour correctly after the buyer sorts or edits.
"""

from __future__ import annotations

from datetime import UTC, datetime, time
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.formatting.rule import CellIsRule, DataBarRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from . import config
from .compare import CHANGE_LABELS, highlights
from .summary import Summary
from .xlsx import make_reproducible

INK = "0F1B2D"
BLUE = "2952CC"
BLUE_DARK = "1F3FA3"
MUTED = "5A6578"
LINE = "E3E8F0"
RED, RED_FILL = "B42318", "FDECEA"
GREEN, GREEN_FILL = "1E7B34", "E4F4E8"
AMBER, AMBER_FILL = "A15C07", "FDF1DE"
GBP = "£#,##0.00"
GBP_WHOLE = "£#,##0"
PCT = "+0.0%;-0.0%;0.0%"
INT = "#,##0"

TITLE = Font(name="Calibri", size=18, bold=True, color=INK)
SUBTITLE = Font(name="Calibri", size=11, color=MUTED)
NOTE = Font(name="Calibri", size=10, italic=True, color=MUTED)
HEADER = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor=INK)
LABEL = Font(name="Calibri", size=10, bold=True, color=MUTED)
BIG = Font(name="Calibri", size=22, bold=True, color=INK)
SECTION = Font(name="Calibri", size=13, bold=True, color=INK)
KPI_TOP = Border(top=Side(style="thick", color=BLUE))
THIN = Border(bottom=Side(style="thin", color=LINE))
LINK = Font(name="Calibri", size=11, color=BLUE, underline="single")


def _clean(value):
    if value is None or value is pd.NA:
        return None
    if isinstance(value, float) and pd.isna(value):
        return None
    return value


def _title(ws: Worksheet, title: str, subtitle: str) -> None:
    ws["A1"] = title
    ws["A1"].font = TITLE
    ws["A2"] = subtitle
    ws["A2"].font = SUBTITLE
    ws.sheet_view.showGridLines = False


def _table(
    ws: Worksheet,
    df: pd.DataFrame,
    start_row: int,
    formats: dict[str, str] | None = None,
    widths: dict[str, float] | None = None,
    freeze: bool = True,
) -> int:
    """Write df with a styled header at start_row; returns the last row used."""
    formats, widths = formats or {}, widths or {}
    for c, name in enumerate(df.columns, start=1):
        cell = ws.cell(row=start_row, column=c, value=name)
        cell.font, cell.fill = HEADER, HEADER_FILL
        cell.alignment = Alignment(vertical="center")
        width = widths.get(name)
        if width is not None:
            ws.column_dimensions[get_column_letter(c)].width = width
    for r, values in enumerate(df.itertuples(index=False), start=start_row + 1):
        for c, (name, value) in enumerate(zip(df.columns, values, strict=True), start=1):
            cell = ws.cell(row=r, column=c, value=_clean(value))
            cell.border = THIN
            if name in formats:
                cell.number_format = formats[name]
    last = start_row + len(df)
    if freeze:
        ws.freeze_panes = ws.cell(row=start_row + 1, column=1)
        ws.auto_filter.ref = f"A{start_row}:{get_column_letter(len(df.columns))}{max(last, start_row + 1)}"
    return last


def _kpi(ws: Worksheet, col: int, label: str, value, fmt: str, note: str) -> None:
    for row in (4, 5, 6):
        ws.cell(row=row, column=col).alignment = Alignment(horizontal="left")
    ws.cell(row=4, column=col, value=label).font = LABEL
    ws.cell(row=4, column=col).border = KPI_TOP
    big = ws.cell(row=5, column=col, value=value)
    big.font, big.number_format = BIG, fmt
    ws.cell(row=6, column=col, value=note).font = SUBTITLE


def _bar_chart(title: str, data: Reference, cats: Reference, fmt: str, horizontal: bool) -> BarChart:
    chart = BarChart()
    chart.type = "bar" if horizontal else "col"
    chart.title = title
    chart.style = 10
    chart.legend = None
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    series = chart.series[0]
    series.graphicalProperties.solidFill = BLUE
    series.graphicalProperties.line.solidFill = BLUE
    series.dLbls = DataLabelList()
    series.dLbls.showVal = True
    series.dLbls.numFmt = fmt
    chart.y_axis.numFmt = fmt
    chart.y_axis.majorGridlines = None
    chart.gapWidth = 60
    chart.height, chart.width = 7.5, 15.5
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    if horizontal:
        chart.x_axis.scaling.orientation = "maxMin"  # first row at the top
    return chart


def _compared_note(summary: Summary) -> str:
    if summary.previous_date is None:
        return "First run: nothing to compare with yet."
    note = f"Compared with the run of {summary.previous_date:%d %b %Y}"
    if summary.previous_simulated:
        note += " (simulated for this demo: the sandbox's prices never change)"
    return note + "."


def _changes_table(changes: pd.DataFrame) -> pd.DataFrame:
    """Changes in reader-friendly columns; % as a fraction so Excel formats it."""
    out = pd.DataFrame(
        {
            "Change": changes["change"].map(CHANGE_LABELS),
            "Product": changes["title"],
            "Category": changes["category"],
            "Was": changes["old_value"],
            "Now": changes["new_value"],
            "Change %": changes["change_pct"].astype("Float64") / 100,
            "In stock now": changes["stock_now"],
            "Flag": changes["low_stock"].map({True: "Low stock", False: ""}),
            "UPC": changes["upc"],
        }
    )
    return out.astype(object).where(out.notna(), None)


def _change_value_formats(ws: Worksheet, changes: pd.DataFrame, first_row: int) -> None:
    """'Was' and 'Now' hold prices for price and listing changes, copies for stock changes."""
    for offset, kind in enumerate(changes["change"]):
        fmt = GBP if kind in ("price_up", "price_down", "new_listing", "removed_listing") else INT
        ws.cell(row=first_row + offset, column=4).number_format = fmt
        ws.cell(row=first_row + offset, column=5).number_format = fmt


def _colour_changes(ws: Worksheet, first: int, last: int) -> None:
    if last < first:
        return
    rules = [
        ('$A{r}="Price up"', RED, None),
        ('$A{r}="Price down"', GREEN, None),
        ('$A{r}="Sold out"', RED, RED_FILL),
        ('$A{r}="Back in stock"', GREEN, GREEN_FILL),
    ]
    for formula, colour, fill in rules:
        rule = FormulaRule(
            formula=[formula.format(r=first)],
            font=Font(color=colour, bold=True),
            fill=PatternFill("solid", fgColor=fill) if fill else None,
        )
        ws.conditional_formatting.add(f"A{first}:A{last}", rule)
    ws.conditional_formatting.add(
        f"H{first}:H{last}",
        CellIsRule(
            operator="equal",
            formula=['"Low stock"'],
            font=Font(color=AMBER, bold=True),
            fill=PatternFill("solid", fgColor=AMBER_FILL),
        ),
    )
    ws.conditional_formatting.add(
        f"F{first}:F{last}", CellIsRule(operator="greaterThan", formula=["0"], font=Font(color=RED, bold=True))
    )
    ws.conditional_formatting.add(
        f"F{first}:F{last}", CellIsRule(operator="lessThan", formula=["0"], font=Font(color=GREEN, bold=True))
    )


def summary_sheet(wb: Workbook, s: Summary) -> None:
    ws = wb.active
    ws.title = "Summary"
    _title(
        ws,
        "Competitor price and stock monitor",
        f"{config.SITE_NAME}, scraped {s.run_date:%d %b %Y}. {_compared_note(s)}",
    )
    for col, width in zip("ABCDEFGHI", (34, 20, 18, 14, 14, 12, 13, 12, 18), strict=True):
        ws.column_dimensions[col].width = width

    _kpi(
        ws,
        1,
        "Products tracked",
        s.products,
        INT,
        f"{s.categories} categories, {s.log['duplicates_dropped']} duplicates",
    )
    _kpi(ws, 2, "Price changes", s.price_changes, INT, f"{s.counts['price_up']} up, {s.counts['price_down']} down")
    _kpi(ws, 3, "Stock changes", s.stock_changes, INT, f"{s.counts['back_in_stock']} back in stock")
    _kpi(ws, 5, "New / removed", f"{s.counts['new_listing']} / {s.counts['removed_listing']}", "@", "listings")
    _kpi(ws, 7, "Low stock", s.low_stock, INT, f"{config.LOW_STOCK} or fewer copies")

    row = 9
    ws.cell(row=row, column=1, value="Highlights since the last run: the biggest change of each kind").font = SECTION
    top = highlights(s.changes, 12)
    table = _changes_table(top)
    last = _table(ws, table, row + 1, {"Change %": PCT, "In stock now": INT}, freeze=False)
    _change_value_formats(ws, top, row + 2)
    _colour_changes(ws, row + 2, last)
    ws.cell(row=last + 1, column=1, value="Every change is on the Changes sheet.").font = NOTE

    # Chart data, each block in its own band so charts never overlap a table.
    row = last + 4
    ws.cell(row=row, column=1, value="How prices are spread").font = SECTION
    ws.cell(
        row=row + 1,
        column=1,
        value=f"£{s.price_min:.2f} to £{s.price_max:.2f}; median £{s.price_median:.2f}, "
        f"middle half £{s.price_q1:.2f} to £{s.price_q3:.2f}.",
    ).font = SUBTITLE
    bands = pd.DataFrame({"Price band": [b for b, _ in s.price_bands], "Products": [n for _, n in s.price_bands]})
    band_last = _table(ws, bands, row + 2, {"Products": INT}, freeze=False)
    ws.add_chart(
        _bar_chart(
            "Products by price band",
            Reference(ws, min_col=2, min_row=row + 2, max_row=band_last),
            Reference(ws, min_col=1, min_row=row + 3, max_row=band_last),
            "0",
            horizontal=False,
        ),
        f"D{row}",
    )

    row = max(band_last, row + 15) + 2
    ws.cell(row=row, column=1, value="Ten biggest categories").font = SECTION
    if s.placeholder_products:
        ws.cell(
            row=row + 12,
            column=1,
            value=f"Leaves out {s.placeholder_products:,} products in the catch-all categories "
            f"{' and '.join(sorted(config.PLACEHOLDER_CATEGORIES))}.",
        ).font = NOTE
    cats = s.named_categories.head(10)[["category", "products", "avg_price"]].rename(
        columns={"category": "Category", "products": "Products", "avg_price": "Average price"}
    )
    cat_last = _table(ws, cats, row + 1, {"Products": INT, "Average price": GBP}, freeze=False)
    ws.add_chart(
        _bar_chart(
            "Average price, ten biggest categories",
            Reference(ws, min_col=3, min_row=row + 1, max_row=cat_last),
            Reference(ws, min_col=1, min_row=row + 2, max_row=cat_last),
            GBP_WHOLE,
            horizontal=True,
        ),
        f"D{row}",
    )
    row = max(cat_last, row + 15) + 2
    ws.cell(
        row=row,
        column=1,
        value="Books to Scrape is a practice site for web scraping: its prices and ratings are randomly assigned.",
    ).font = NOTE


def products_sheet(wb: Workbook, products: pd.DataFrame, s: Summary) -> None:
    ws = wb.create_sheet("Products")
    _title(
        ws,
        f"All products, {s.run_date:%d %b %Y}",
        f"{s.products:,} products from {s.log['catalogue_pages']} catalogue pages.",
    )
    table = pd.DataFrame(
        {
            "Title": products["title"],
            "Category": products["category"],
            "Price": products["price_gbp"],
            "In stock": products["in_stock"].map({True: "Yes", False: "No"}),
            "Copies": products["stock_count"],
            "Rating (1-5)": products["rating"],
            "Reviews": products["reviews"],
            "UPC": products["upc"],
            "Link": products["url"],
        }
    ).sort_values(["Category", "Title"], key=lambda col: col.str.lower() if col.dtype != float else col)
    table = table.astype(object).where(table.notna(), None)
    last = _table(
        ws,
        table,
        4,
        {"Price": GBP, "Copies": INT, "Rating (1-5)": "0", "Reviews": INT},
        {
            "Title": 52,
            "Category": 20,
            "Price": 10,
            "In stock": 10,
            "Copies": 9,
            "Rating (1-5)": 12,
            "Reviews": 9,
            "UPC": 19,
            "Link": 14,
        },
    )
    for r in range(5, last + 1):
        link = ws.cell(row=r, column=9)
        if link.value:
            link.hyperlink = link.value
            link.value = "Open page"
            link.font = LINK
    ws.conditional_formatting.add(
        f"A5:I{last}",
        FormulaRule(formula=['$D5="No"'], fill=PatternFill("solid", fgColor=RED_FILL), font=Font(color=RED)),
    )
    ws.conditional_formatting.add(
        f"E5:E{last}",
        FormulaRule(
            formula=[f'AND($D5="Yes",ISNUMBER($E5),$E5<={config.LOW_STOCK})'],
            fill=PatternFill("solid", fgColor=AMBER_FILL),
            font=Font(color=AMBER, bold=True),
        ),
    )


def changes_sheet(wb: Workbook, s: Summary) -> None:
    ws = wb.create_sheet("Changes")
    _title(ws, "What changed since the last run", _compared_note(s))
    table = _changes_table(s.changes)
    last = _table(
        ws,
        table,
        4,
        {"Change %": PCT, "In stock now": INT},
        {
            "Change": 16,
            "Product": 48,
            "Category": 20,
            "Was": 11,
            "Now": 11,
            "Change %": 11,
            "In stock now": 13,
            "Flag": 12,
            "UPC": 19,
        },
    )
    _change_value_formats(ws, s.changes, 5)
    _colour_changes(ws, 5, last)
    if s.changes.empty:
        ws.cell(row=5, column=1, value="No changes since the last run.").font = NOTE


def categories_sheet(wb: Workbook, s: Summary) -> None:
    ws = wb.create_sheet("Categories")
    _title(ws, "Categories", f"{s.categories} categories, biggest first.")
    table = s.by_category.rename(
        columns={
            "category": "Category",
            "products": "Products",
            "min_price": "Cheapest",
            "median_price": "Median price",
            "max_price": "Dearest",
            "avg_price": "Average price",
            "units": "Copies in stock",
            "avg_rating": "Average rating",
        }
    )
    last = _table(
        ws,
        table,
        4,
        {
            "Products": INT,
            "Cheapest": GBP,
            "Median price": GBP,
            "Dearest": GBP,
            "Average price": GBP,
            "Copies in stock": INT,
            "Average rating": "0.0",
        },
        {
            "Category": 22,
            "Products": 11,
            "Cheapest": 11,
            "Median price": 13,
            "Dearest": 11,
            "Average price": 14,
            "Copies in stock": 15,
            "Average rating": 15,
        },
    )
    if last >= 5:
        ws.conditional_formatting.add(
            f"B5:B{last}", DataBarRule(start_type="num", start_value=0, end_type="max", color=BLUE)
        )


def run_log_sheet(wb: Workbook, s: Summary) -> None:
    ws = wb.create_sheet("Run log")
    _title(ws, "How this data was collected", "Every run records what it fetched and anything it could not use.")
    log = s.log
    rows = [
        ("Source", log["source"]),
        ("Started", log["started_at"]),
        ("Duration", f"{log['duration_seconds'] // 60} min {log['duration_seconds'] % 60} s"),
        ("robots.txt", log["robots_txt"]),
        ("User-Agent", log["user_agent"]),
        ("Delay between requests", f"{log['delay_seconds']:g} s, one request at a time"),
        ("Catalogue pages", log["catalogue_pages"]),
        ("Product pages", log["product_links"]),
        ("Requests sent", log["requests"]),
        ("Pages reused from cache", log.get("cache_hits", 0)),
        ("Retries", log["retries"]),
        ("Pages failed", log["pages_failed"]),
        ("Blocked by robots.txt", log["blocked_by_robots"]),
        ("Duplicates dropped", log["duplicates_dropped"]),
        ("Missing fields left blank", log["missing_fields"]),
        ("Downloaded", f"{log['megabytes']} MB"),
    ]
    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 60
    for offset, (label, value) in enumerate(rows):
        ws.cell(row=4 + offset, column=1, value=label).font = LABEL
        cell = ws.cell(row=4 + offset, column=2, value=value)
        cell.alignment = Alignment(horizontal="left")
        cell.border = THIN
    row = 4 + len(rows) + 2
    ws.cell(row=row, column=1, value="Issues").font = SECTION
    if s.issues.empty:
        ws.cell(row=row + 1, column=1, value="None: every page was fetched and every field was found.").font = NOTE
    else:
        issues = s.issues.rename(columns={"kind": "Kind", "url": "Page", "detail": "Detail"})
        _table(ws, issues, row + 1, widths={"Kind": 28, "Page": 60, "Detail": 50}, freeze=False)


def write_excel(products: pd.DataFrame, summary: Summary, path: Path) -> Path:
    wb = Workbook()
    summary_sheet(wb, summary)
    products_sheet(wb, products, summary)
    changes_sheet(wb, summary)
    categories_sheet(wb, summary)
    run_log_sheet(wb, summary)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    make_reproducible(path, datetime.combine(summary.run_date, time(12, 0), tzinfo=UTC))
    return path
