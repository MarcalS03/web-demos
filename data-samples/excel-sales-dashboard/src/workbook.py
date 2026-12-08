"""Write the Saltmarsh sales workbook: read me, dashboard, summary tables, clean data, raw data, cleaning log.

Every number is computed in pandas (analysis.py) and written as a value, so the KPIs and the
native Excel charts show correctly in any spreadsheet app, with no recalculation needed.
"""

from __future__ import annotations

import datetime as dt
import re
import zipfile
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.marker import DataPoint, Marker
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, TwoCellAnchor
from openpyxl.drawing.text import CharacterProperties, Font as DrawingFont, Paragraph, ParagraphProperties
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from analysis import MONTHS, WEEKDAYS, Summary, euro

# Fixed "created" and "modified" date for the workbook, so rebuilds are byte-identical.
BUILD_STAMP = dt.datetime(2026, 1, 1)

# Saltmarsh palette, from restaurant/css/styles.css.
SEA, SEA_DARK, MIST, CORAL = "2F5D55", "234842", "DFE9E4", "B4472F"
SAND, SAND_DEEP, PAPER, INK, INK_SOFT, LINE = "F6F1E8", "ECE4D6", "FFFDF8", "1D2B2A", "46524F", "DDD4C4"
CORAL_TINT, GRID = "FBE9E4", "E3E6E8"

HEAD_FONT = "Georgia"  # a serif every Excel install has, standing in for the site's Fraunces
BODY_FONT = "Calibri"

EUR = '"€"#,##0'
EUR2 = '"€"#,##0.00'
PCT = "0%"
PCT1 = "+0.0%;-0.0%;0.0%"
INT = "#,##0"


def fill(color: str) -> PatternFill:
    return PatternFill("solid", start_color=color, end_color=color)


def font(size=11, bold=False, color=INK, name=BODY_FONT, italic=False) -> Font:
    return Font(name=name, size=size, bold=bold, color=color, italic=italic)


def side(color=LINE, style="thin") -> Side:
    return Side(style=style, color=color)


THIN = Border(left=side(), right=side(), top=side(), bottom=side())
HEADER_FILL, HEADER_FONT = fill(SEA), font(10, True, "FFFFFF")
WRAP = Alignment(wrap_text=True, vertical="top")


# ---------------------------------------------------------------------------
# Chart helpers
# ---------------------------------------------------------------------------

def _text(size=900, color=INK_SOFT, bold=False) -> RichText:
    cp = CharacterProperties(sz=size, b=bold, solidFill=color, latin=DrawingFont(typeface=BODY_FONT))
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=cp), endParaRPr=cp)])


def _style_chart(chart, y_format: str | None = None) -> None:
    chart.legend = None
    chart.title = None
    chart.style = 2
    chart.graphical_properties = GraphicalProperties(ln=LineProperties(noFill=True))
    for axis in (chart.x_axis, chart.y_axis):
        axis.delete = False
        axis.txPr = _text()
        axis.spPr = GraphicalProperties(ln=LineProperties(solidFill=LINE))
    chart.x_axis.majorGridlines = None
    chart.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill=GRID))
    chart.y_axis.majorTickMark = "none"
    chart.x_axis.majorTickMark = "none"
    if y_format:
        chart.y_axis.number_format = y_format


def _labels(series, position: str = "outEnd") -> None:
    """Show values on the bars, in the number format of the source cells."""
    series.dLbls = DataLabelList()
    for flag in ("showLegendKey", "showCatName", "showSerName", "showPercent", "showBubbleSize", "showLeaderLines"):
        setattr(series.dLbls, flag, False)
    series.dLbls.showVal = True
    series.dLbls.position = position
    series.dLbls.txPr = _text(800, INK)


def _colour(series, color: str, highlight: dict[int, str] | None = None) -> None:
    series.graphicalProperties.solidFill = color
    series.graphicalProperties.line.solidFill = color
    for idx, c in (highlight or {}).items():
        pt = DataPoint(idx=idx)
        pt.graphicalProperties.solidFill = c
        pt.graphicalProperties.line.solidFill = c
        series.dPt.append(pt)


def _place(ws, chart, first_col: int, first_row: int, last_col: int, last_row: int) -> None:
    """Anchor a chart to a block of cells (1-based, inclusive), so it fits the grid in any app."""
    px = 9525  # EMU per pixel
    inset = 6 * px
    col_width = ws.column_dimensions[get_column_letter(last_col)].width or 8.43
    col_px = int(col_width * 7 + 5)  # Excel's pixel width for a Calibri 11 column
    row_px = round((ws.row_dimensions[last_row].height or 15) * 4 / 3)
    anchor = TwoCellAnchor()
    anchor._from = AnchorMarker(col=first_col - 1, row=first_row - 1, colOff=inset, rowOff=inset)
    anchor.to = AnchorMarker(col=last_col - 1, row=last_row - 1, colOff=col_px * px - inset, rowOff=row_px * px - inset)
    chart.anchor = anchor
    ws.add_chart(chart)


# ---------------------------------------------------------------------------
# Generic table writer
# ---------------------------------------------------------------------------

def write_table(ws, top: int, left: int, title: str, note: str | None, headers: list[str],
                rows: list[list], formats: list[str | None], widths: list[float] | None = None) -> tuple[int, int]:
    """Write a titled table. Returns (first data row, last data row)."""
    ws.cell(top, left, title).font = font(13, True, SEA_DARK, HEAD_FONT)
    if note:
        ws.cell(top + 1, left, note).font = font(9, color=INK_SOFT, italic=True)
    head = top + 2
    for j, h in enumerate(headers):
        c = ws.cell(head, left + j, h)
        c.fill, c.font, c.border = HEADER_FILL, HEADER_FONT, THIN
        numeric = formats[j] is not None
        c.alignment = Alignment(horizontal="right" if numeric else "left", vertical="center", wrap_text=True)
    for i, row in enumerate(rows, start=1):
        for j, value in enumerate(row):
            c = ws.cell(head + i, left + j, value)
            c.border = THIN
            c.font = font(10)
            if formats[j]:
                c.number_format = formats[j]
            if i % 2 == 0:
                c.fill = fill("F7F8F8")
    if widths:
        for j, w in enumerate(widths):
            if w is None:
                continue
            letter = get_column_letter(left + j)
            ws.column_dimensions[letter].width = max(ws.column_dimensions[letter].width or 0, w)
    return head + 1, head + len(rows)


# ---------------------------------------------------------------------------
# Sheets
# ---------------------------------------------------------------------------

def build_summary(ws, s: Summary) -> dict[str, tuple]:
    """Write every table behind the dashboard. Returns cell positions the charts use."""
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 2
    pos: dict[str, tuple] = {}
    top = 2
    ws.cell(1, 2, "Summary tables: the numbers behind every chart on the Dashboard sheet."
                  " Fictional business, synthetic data.").font = font(10, color=INK_SOFT, italic=True)

    m = s.monthly
    rows = [[r.month_name, r.net_sales, r.orders, r.aov, r.trading_days, r.sales_per_day,
             None if pd.isna(r.mom_change) else r.mom_change, r.month_name[:3]] for r in m.itertuples()]
    first, last = write_table(ws, top, 2, "Sales by month", "Net sales after refunds. Month-on-month compares each month with the one before.",
                              ["Month", "Net sales", "Orders", "Average order", "Trading days", "Sales per trading day", "Change on previous month", "Chart label"],
                              rows, [None, EUR, INT, EUR2, INT, EUR, PCT1, None], [22, 13, 10, 13, 12, 14, 14, 10])
    pos["monthly"] = (first, last)
    top = last + 3

    w = s.weekday
    rows = [[r.weekday_name, r.net_sales, r.orders, r.trading_days, r.avg_sales_per_day, r.avg_orders_per_day, r.share_of_sales,
             r.weekday_name[:3]] for r in w.itertuples()]
    first, last = write_table(ws, top, 2, "Sales by weekday", "Averages divide by the number of days the café traded on that weekday.",
                              ["Weekday", "Net sales", "Orders", "Trading days", "Average sales per day", "Average orders per day", "Share of sales", "Chart label"],
                              rows, [None, EUR, INT, INT, EUR, "0.0", PCT, None])
    pos["weekday"] = (first, last)
    top = last + 3

    h = s.hourly
    rows = [[f"{hour:02d}:00", r.orders, r.net_sales, r.share_of_orders] for hour, r in zip(h.index, h.itertuples())]
    first, last = write_table(ws, top, 2, "Orders by hour of the day", "Hour the bill was paid. The gap is the break between lunch and supper.",
                              ["Hour", "Orders", "Net sales", "Share of orders"], rows, [None, INT, EUR, PCT])
    pos["hourly"] = (first, last)
    top = last + 3

    p = s.products
    rows = [[rank, r.item, r.category, r.qty, r.gross_sales, r.refunds, r.net_sales, r.share_of_sales]
            for rank, r in zip(p.index, p.itertuples())]
    first, last = write_table(ws, top, 2, "Products ranked by net sales", "Quantity counts items sold; refunds are taken off net sales.",
                              ["Rank", "Product", "Menu", "Quantity sold", "Gross sales", "Refunds", "Net sales", "Share of sales"],
                              rows, [INT, None, None, INT, EUR, EUR, EUR, "0.0%"], [None, 30, 15])
    pos["products"] = (first, last)
    top = last + 3

    c = s.categories
    rows = [[name, r.net_sales, r.qty, r.share_of_sales] for name, r in zip(c.index, c.itertuples())]
    first, last = write_table(ws, top, 2, "Sales by menu", None, ["Menu", "Net sales", "Items sold", "Share of sales"],
                              rows, [None, EUR, INT, PCT])
    pos["categories"] = (first, last)
    top = last + 3

    d = s.dayparts
    rows = [[name, r.services, r.net_sales, r.sales_per_service, r.orders, r.aov, r.share_of_sales]
            for name, r in zip(d.index, d.itertuples())]
    first, last = write_table(ws, top, 2, "Daytime vs supper", "Supper is bills paid from 18:00, Thursday to Saturday. A service is one day's daytime or one evening's supper.",
                              ["Service", "Services", "Net sales", "Sales per service", "Orders", "Average bill", "Share of sales"],
                              rows, [None, INT, EUR, EUR, INT, EUR2, PCT])
    pos["dayparts"] = (first, last)
    top = last + 3

    pay = s.payments
    rows = [[name, r.orders, r.net_sales, r.share_of_orders] for name, r in zip(pay.index, pay.itertuples())]
    first, last = write_table(ws, top, 2, "Payment method", None, ["Payment", "Orders", "Net sales", "Share of orders"],
                              rows, [None, INT, EUR, PCT])
    top = last + 3

    hm = s.heatmap
    rows = [[day] + [float(v) for v in hm.loc[day]] for day in hm.index]
    first, last = write_table(ws, top, 2, "Average orders per hour, by weekday", "Orders in that hour divided by the number of days traded on that weekday.",
                              ["Weekday"] + [f"{hour:02d}:00" for hour in hm.columns], rows, [None] + ["0.0"] * len(hm.columns))
    pos["heatmap"] = (first, last)
    ws.freeze_panes = "A2"
    return pos


def _kpi(ws, col: int, label: str, value, number_format: str | None, note: str) -> None:
    ws.merge_cells(start_row=5, start_column=col, end_row=5, end_column=col + 2)
    ws.merge_cells(start_row=6, start_column=col, end_row=6, end_column=col + 2)
    ws.merge_cells(start_row=7, start_column=col, end_row=7, end_column=col + 2)
    gap = side(SAND, "thick")
    for r in (5, 6, 7):
        for c in range(col, col + 3):
            cell = ws.cell(r, c)
            cell.fill = fill("FFFFFF")
            cell.border = Border(left=gap if c == col else None, right=gap if c == col + 2 else None,
                                 top=side(SEA, "medium") if r == 5 else None)
    a = ws.cell(5, col, label.upper())
    a.font, a.alignment = font(9, True, INK_SOFT), Alignment(indent=1, vertical="bottom")
    b = ws.cell(6, col, value)
    b.font, b.alignment = font(22, True, INK, HEAD_FONT), Alignment(horizontal="left", indent=1, vertical="center")
    if number_format:
        b.number_format = number_format
    n = ws.cell(7, col, note)
    n.font, n.alignment = font(9, color=SEA), Alignment(indent=1, vertical="top")


def build_dashboard(ws, summary_ws, s: Summary, pos: dict, findings: list[dict], counts: dict, impact: dict) -> None:
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    ws.column_dimensions["A"].width = 2.5
    for c in range(2, 20):
        ws.column_dimensions[get_column_letter(c)].width = 9.7
    ws.column_dimensions["T"].width = 2.5
    last_row = 62
    for r in range(1, last_row + 1):
        for c in range(1, 21):
            ws.cell(r, c).fill = fill(SAND)
    heights = {1: 10, 2: 36, 3: 20, 4: 12, 5: 22, 6: 36, 7: 20, 8: 14, 9: 22, 24: 14, 25: 22, 42: 14, 43: 22, 52: 14, 53: 24}
    for r, h in heights.items():
        ws.row_dimensions[r].height = h

    k = s.kpis
    ws.merge_cells("B2:S2")
    ws.merge_cells("B3:S3")
    t = ws["B2"]
    t.value = "Saltmarsh Café & Kitchen  ·  Sales dashboard 2025"
    t.font, t.alignment = font(20, True, "FFFFFF", HEAD_FONT), Alignment(indent=1, vertical="center")
    first_day = dt.date.fromisoformat(k["first_day"])
    last_day = dt.date.fromisoformat(k["last_day"])
    first = f"{first_day.day} {first_day:%b}"
    last = f"{last_day.day} {last_day:%b %Y}"
    sub = ws["B3"]
    sub.value = (f"Fictional business, synthetic data  ·  {first} - {last}  ·  {k['trading_days']} trading days  ·  "
                 f"cleaned from 12 till exports ({counts['Raw rows read']:,} raw rows)")
    sub.font, sub.alignment = font(10, color="FFFFFF"), Alignment(indent=1, vertical="top")
    for r in (2, 3):
        for c in range(2, 20):
            ws.cell(r, c).fill = fill(SEA)

    m = s.monthly
    best = int(m["net_sales"].idxmax())
    busiest = s.weekday["net_sales"].idxmax()
    peak_hour = int(s.hourly["orders"].idxmax())
    _kpi(ws, 2, "Net sales", k["net_sales"], EUR, f"after {euro(k['refunds'])} of refunds")
    _kpi(ws, 5, "Orders", k["orders"], INT, f"{k['orders_per_day']:.0f} a day on average")
    _kpi(ws, 8, "Average order", k["aov"], EUR2, f"{k['items_per_order']:.1f} items per order")
    mom = m.loc[best, "mom_change"]
    best_note = euro(m.loc[best, 'net_sales']) + ("" if pd.isna(mom) else f", {mom:+.0%} on {MONTHS[best - 2]}")
    _kpi(ws, 11, "Best month", MONTHS[best - 1], None, best_note)
    _kpi(ws, 14, "Busiest day", WEEKDAYS[busiest], None, f"{s.weekday.loc[busiest, 'share_of_sales']:.0%} of the year's sales")
    _kpi(ws, 17, "Peak hour", f"{peak_hour:02d}:00-{peak_hour + 1:02d}:00", None,
         f"{s.hourly.loc[peak_hour, 'share_of_orders']:.0%} of all orders")

    def heading(cell: str, text: str, color=SEA_DARK) -> None:
        ws[cell] = text
        ws[cell].font = font(11, True, color)
        ws[cell].alignment = Alignment(vertical="bottom")

    def panel(c1: int, r1: int, c2: int, r2: int) -> None:
        for r in range(r1, r2 + 1):
            for c in range(c1, c2 + 1):
                cell = ws.cell(r, c)
                cell.fill = fill("FFFFFF")
                cell.border = Border(left=side() if c == c1 else None, right=side() if c == c2 else None,
                                     top=side() if r == r1 else None, bottom=side() if r == r2 else None)

    # Row 1 of charts: monthly sales with month-on-month change, and the menu mix.
    heading("B9", "Net sales by month (bars) and change on the previous month (line)")
    heading("M9", "Sales by menu")
    panel(2, 10, 12, 23)
    panel(13, 10, 19, 23)
    first_m, last_m = pos["monthly"]
    bar = BarChart()
    bar.type, bar.gapWidth = "col", 45
    bar.add_data(Reference(summary_ws, min_col=3, min_row=first_m - 1, max_row=last_m), titles_from_data=True)
    bar.set_categories(Reference(summary_ws, min_col=9, min_row=first_m, max_row=last_m))
    _style_chart(bar, EUR)
    _colour(bar.series[0], SEA, {best - 1: CORAL})
    line = LineChart()
    line.add_data(Reference(summary_ws, min_col=8, min_row=first_m - 1, max_row=last_m), titles_from_data=True)
    line.y_axis.axId = 200
    line.y_axis.crosses = "max"
    line.y_axis.number_format = "+0%;-0%;0%"
    line.y_axis.delete = False
    line.y_axis.txPr = _text()
    line.y_axis.majorGridlines = None
    line.y_axis.majorTickMark = "none"
    line.y_axis.spPr = GraphicalProperties(ln=LineProperties(noFill=True))
    ser = line.series[0]
    ser.graphicalProperties.line.solidFill = INK
    ser.graphicalProperties.line.width = 19050
    ser.marker = Marker(symbol="circle", size=6)
    ser.marker.graphicalProperties = GraphicalProperties(solidFill=INK, ln=LineProperties(solidFill=INK))
    ser.smooth = False
    bar.x_axis.tickLblSkip = 1
    bar += line
    _place(ws, bar, 2, 10, 12, 23)

    first_c, last_c = pos["categories"]
    cat = BarChart()
    cat.type, cat.gapWidth = "bar", 40
    cat.add_data(Reference(summary_ws, min_col=3, min_row=first_c - 1, max_row=last_c), titles_from_data=True)
    cat.set_categories(Reference(summary_ws, min_col=2, min_row=first_c, max_row=last_c))
    _style_chart(cat, EUR)
    cat.x_axis.scaling.orientation = "maxMin"
    cat.y_axis.delete = True
    cat.y_axis.majorGridlines = None
    _colour(cat.series[0], SEA)
    _labels(cat.series[0])
    cat.y_axis.scaling.min, cat.y_axis.scaling.max = 0, float(s.categories["net_sales"].max()) * 1.25
    _place(ws, cat, 13, 10, 19, 23)

    # Row 2 of charts: products, weekdays, hours.
    heading("B25", "Top 10 products by net sales")
    heading("H25", "Average sales per trading day, by weekday")
    heading("N25", "Orders by hour of the day")
    for c1, c2 in ((2, 7), (8, 13), (14, 19)):
        panel(c1, 26, c2, 41)
    first_p, _ = pos["products"]
    top = BarChart()
    top.type, top.gapWidth = "bar", 35
    top.add_data(Reference(summary_ws, min_col=8, min_row=first_p - 1, max_row=first_p + 9), titles_from_data=True)
    top.set_categories(Reference(summary_ws, min_col=3, min_row=first_p, max_row=first_p + 9))
    _style_chart(top, EUR)
    top.x_axis.scaling.orientation = "maxMin"
    top.y_axis.delete = True
    top.y_axis.majorGridlines = None
    _colour(top.series[0], SEA, {0: CORAL})
    _labels(top.series[0])
    top.y_axis.scaling.min, top.y_axis.scaling.max = 0, float(s.products["net_sales"].iloc[0]) * 1.3
    _place(ws, top, 2, 26, 7, 41)

    first_w, last_w = pos["weekday"]
    wd = BarChart()
    wd.type, wd.gapWidth = "col", 40
    wd.add_data(Reference(summary_ws, min_col=6, min_row=first_w - 1, max_row=last_w), titles_from_data=True)
    wd.set_categories(Reference(summary_ws, min_col=9, min_row=first_w, max_row=last_w))
    _style_chart(wd, EUR)
    _colour(wd.series[0], SEA, {int(busiest): CORAL})
    _labels(wd.series[0])
    wd.y_axis.scaling.min = 0
    _place(ws, wd, 8, 26, 13, 41)

    first_h, last_h = pos["hourly"]
    hr = BarChart()
    hr.type, hr.gapWidth = "col", 30
    hr.add_data(Reference(summary_ws, min_col=3, min_row=first_h - 1, max_row=last_h), titles_from_data=True)
    hr.set_categories(Reference(summary_ws, min_col=2, min_row=first_h, max_row=last_h))
    _style_chart(hr, INT)
    _colour(hr.series[0], SEA, {list(s.hourly.index).index(peak_hour): CORAL})
    hr.x_axis.tickLblSkip = 1
    hr.x_axis.txPr = _text(800)
    _place(ws, hr, 14, 26, 19, 41)

    # Row 3: heat map built from cells with conditional formatting, and daytime vs supper.
    heading("B43", "When it's busy: average orders per hour (darker = busier; a dot = closed)")
    heading("O43", "Daytime vs supper")
    hm = s.heatmap
    hours = list(hm.columns)
    ws.cell(44, 2).fill = fill("FFFFFF")
    for j, hour in enumerate(hours):
        c = ws.cell(44, 3 + j, f"{hour:02d}:00")
        c.font, c.alignment, c.fill = font(9, True, INK_SOFT), Alignment(horizontal="center"), fill("FFFFFF")
    for i, day in enumerate(hm.index):
        r = 45 + i
        label = ws.cell(r, 2, day[:3])
        label.font, label.alignment, label.fill = font(10, True, INK), Alignment(indent=1, vertical="center"), fill("FFFFFF")
        for j, hour in enumerate(hours):
            c = ws.cell(r, 3 + j, round(float(hm.loc[day, hour]), 1))
            c.number_format = '0.0;-0.0;"·"'
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.font = font(10, color=INK)
            c.border = Border(left=side("FFFFFF", "medium"), right=side("FFFFFF", "medium"),
                              top=side("FFFFFF", "medium"), bottom=side("FFFFFF", "medium"))
    for r in range(45, 52):
        ws.row_dimensions[r].height = 21
    area = f"C45:{get_column_letter(2 + len(hours))}51"
    ws.conditional_formatting.add(area, ColorScaleRule(start_type="num", start_value=0, start_color="F4F6F5",
                                                       mid_type="percentile", mid_value=50, mid_color="9DBBB3",
                                                       end_type="max", end_color=SEA))
    ws.conditional_formatting.add(area, CellIsRule(operator="greaterThanOrEqual",
                                                   formula=[str(round(float(hm.to_numpy().max()) * 0.62, 1))],
                                                   font=Font(color="FFFFFF", bold=True)))
    panel(15, 44, 19, 51)
    d = s.dayparts
    rows = [("", "Daytime", "Supper", None),
            ("Services in the year", d.loc["Daytime", "services"], d.loc["Supper", "services"], INT),
            ("Net sales", d.loc["Daytime", "net_sales"], d.loc["Supper", "net_sales"], EUR),
            ("Share of sales", d.loc["Daytime", "share_of_sales"], d.loc["Supper", "share_of_sales"], PCT),
            ("Sales per service", d.loc["Daytime", "sales_per_service"], d.loc["Supper", "sales_per_service"], EUR),
            ("Orders", d.loc["Daytime", "orders"], d.loc["Supper", "orders"], INT),
            ("Average bill", d.loc["Daytime", "aov"], d.loc["Supper", "aov"], EUR2)]
    for i, (label, day_v, sup_v, fmt) in enumerate(rows):
        r = 45 + i
        ws.merge_cells(start_row=r, start_column=15, end_row=r, end_column=17)
        a = ws.cell(r, 15, label)
        a.font, a.alignment = font(10, i == 0, INK_SOFT if i else INK), Alignment(indent=1, vertical="center")
        for col, v in ((18, day_v), (19, sup_v)):
            c = ws.cell(r, col, v)
            c.alignment = Alignment(horizontal="right", vertical="center", indent=1)
            c.font = font(10, True, SEA_DARK if col == 18 else CORAL) if i == 0 else font(10, i == 4)
            if fmt:
                c.number_format = fmt

    # Findings.
    ws.merge_cells("B53:S53")
    ws["B53"] = "What the owner should do"
    ws["B53"].font = font(14, True, CORAL, HEAD_FONT)
    ws["B53"].alignment = Alignment(vertical="bottom")
    for i, f in enumerate(findings):
        r = 54 + i
        ws.row_dimensions[r].height = 33
        n = ws.cell(r, 2, i + 1)
        n.font, n.alignment = font(16, True, CORAL, HEAD_FONT), Alignment(horizontal="center", vertical="top")
        ws.merge_cells(start_row=r, start_column=3, end_row=r, end_column=19)
        text = ws.cell(r, 3)
        text.value = CellRichText(TextBlock(InlineFont(rFont=BODY_FONT, sz=10, b=True, color=INK), f["title"] + ". "),
                                  TextBlock(InlineFont(rFont=BODY_FONT, sz=10, color=INK_SOFT), f["detail"]))
        text.alignment = WRAP
        for c in range(2, 20):
            ws.cell(r, c).fill = fill("FFFFFF")
            ws.cell(r, c).border = Border(bottom=side(SAND, "medium"))
    note_row = 54 + len(findings) + 1
    ws.merge_cells(start_row=note_row, start_column=2, end_row=note_row, end_column=19)
    q = ws.cell(note_row, 2,
                f"Data quality: {counts['Raw rows read']:,} raw rows from two tills became {counts['Clean rows']:,} clean sales lines. "
                f"Summing the raw files as received would overstate the year by {euro(impact['overstated_by'])}. "
                "Every fix is listed on the Cleaning log sheet.")
    q.font = font(9, color=INK_SOFT, italic=True)
    ws.merge_cells(start_row=note_row + 1, start_column=2, end_row=note_row + 1, end_column=19)
    ws.cell(note_row + 1, 2, "Saltmarsh Café & Kitchen is a fictional business and all data in this workbook is synthetic, "
                             "generated for a portfolio sample.").font = font(9, color=INK_SOFT, italic=True)

    ws.print_area = f"A1:T{note_row + 1}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True
    ws.page_margins.left = ws.page_margins.right = 0.3
    ws.page_margins.top = ws.page_margins.bottom = 0.4


def build_clean(ws, clean: pd.DataFrame) -> None:
    headers = ["Receipt", "Date", "Time", "Product", "Menu", "Qty", "Unit price", "Line total", "Payment",
               "Refund", "Service", "Till"]
    ws.append(headers)
    ts = clean["timestamp"]
    service = (ts.dt.hour >= 18).map({True: "Supper", False: "Daytime"})
    data = zip(clean["receipt"], ts.dt.date, ts.dt.time, clean["item"], clean["category"], clean["qty"].astype(int),
               clean["unit_price"].astype(float), clean["line_total"].astype(float), clean["payment"],
               clean["is_refund"].map({True: "Yes", False: "No"}), service, clean["till"].map({"old": "Old", "new": "New"}))
    for row in data:
        ws.append(row)
    n = len(clean) + 1
    for col, fmt in {2: "dd/mm/yyyy", 3: "hh:mm", 7: EUR2, 8: EUR2}.items():
        for (cell,) in ws.iter_rows(min_row=2, max_row=n, min_col=col, max_col=col):
            cell.number_format = fmt
    table = Table(displayName="CleanSales", ref=f"A1:{get_column_letter(len(headers))}{n}")
    table.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
    ws.add_table(table)
    for c in ws[1]:
        c.fill, c.font = HEADER_FILL, HEADER_FONT
    for j, w in enumerate([12, 12, 9, 32, 15, 7, 12, 12, 11, 10, 11, 8], start=1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = "A2"


def build_raw(ws, files: dict[str, list[list[str]]], row_issues: dict) -> None:
    ws.append(["Source file", "Line", "Column 1", "Column 2", "Column 3", "Column 4", "Column 5",
               "Column 6", "Column 7", "Column 8", "Problems found"])
    for c in ws[1]:
        c.fill, c.font = HEADER_FILL, HEADER_FONT
    flagged, header_fill, header_font = fill(CORAL_TINT), fill(SAND_DEEP), font(10, True, INK_SOFT, italic=True)
    r = 1  # track the row ourselves: ws.max_row scans every cell
    for name in sorted(files):
        for line, row in enumerate(files[name], start=1):
            issues = row_issues.get((name, line), [])
            ws.append([name, line, *row, "; ".join(issues) or None])
            r += 1
            if line == 1 or issues:
                for c in range(1, 12):
                    cell = ws.cell(r, c)
                    if line == 1:
                        cell.fill, cell.font = header_fill, header_font
                    else:
                        cell.fill = flagged
    for j, w in enumerate([27, 8, 12, 12, 11, 34, 11, 11, 12, 11, 32], start=1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:K{r}"


STEP_NOTES = {
    "Raw rows read": "Every line in the twelve CSV files, excluding each file's header row.",
    "Blank rows removed": "Empty lines left in the exports.",
    "TOTAL footer rows removed": "The old till adds a TOTAL line at the end of each file; summing it would double the month.",
    "Till test lines removed": "Three 1-cent test lines rung through when the new till was installed on 1 July.",
    "Dates in DD/MM/YYYY format (old till) converted": "Read as day first: 03/04/2025 is 3 April, not 4 March.",
    "Amounts stored as text with a € sign converted to numbers": "The old till writes prices as text such as €3.70.",
    "Misspelt or inconsistently typed product names fixed": "Case, extra spaces, missing accents and '&' vs 'and', matched to the menu.",
    "Old till button labels mapped to full menu names": "The old till printed short labels such as FULL IRISH and STP.",
    "Payment labels standardised (CARD to Card)": "Some lines say CARD or CASH in capitals.",
    "Dates in DD-Mon-YY format (file re-saved in Excel) converted": "The September file was opened and re-saved in Excel, which rewrote every date.",
    "Duplicate rows removed (overlapping exports and till sync glitches)": "The March file repeats 28 February, the October file repeats 30 September, and the till sometimes sent a line twice.",
    "Refund lines kept as negative sales": "Refunds stay in the data as negative lines, so net sales are after refunds.",
    "Clean rows": "Sales lines in the Clean data sheet.",
}


def build_log(ws, counts: dict, impact: dict, checks: list[tuple[str, bool]]) -> None:
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 2
    rows = [[step, n, STEP_NOTES.get(step, "")] for step, n in counts.items()]
    _, last = write_table(ws, 2, 2, "Cleaning log", "Each step and how many rows it touched, in the order applied.",
                          ["Step", "Rows", "What it means"], rows, [None, INT, None], [70, 10, 100])
    for r in range(5, last + 1):
        ws.cell(r, 4).alignment = WRAP
    top = last + 3
    rows = [["Sum of the raw Line Total columns, as received (blank and TOTAL rows skipped)", impact["naive_total"]],
            ["Net sales after cleaning", impact["clean_total"]],
            ["Overstated by duplicates and test lines", impact["overstated_by"]]]
    _, last = write_table(ws, top, 2, "What the mess would have cost", None, ["Measure", "Amount"], rows, [None, EUR2])
    top = last + 3
    rows = [[name, "Passed" if ok else "FAILED"] for name, ok in checks]
    first, last = write_table(ws, top, 2, "Checks run on every build", "The build stops if any of these fail.",
                              ["Check", "Result"], rows, [None, None])
    for r in range(first, last + 1):
        ws.cell(r, 3).font = font(10, True, SEA if ws.cell(r, 3).value == "Passed" else CORAL)


def build_readme(ws, s: Summary, counts: dict) -> None:
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 100
    ws.merge_cells("B2:C2")
    ws["B2"] = "Saltmarsh Café & Kitchen: sales analysis 2025"
    ws["B2"].font = font(22, True, SEA_DARK, HEAD_FONT)
    ws.row_dimensions[2].height = 34
    ws.merge_cells("B3:C3")
    ws["B3"] = "A one-year sales dashboard built from the café's messy till exports."
    ws["B3"].font = font(12, color=INK_SOFT)
    ws.merge_cells("B5:C5")
    ws["B5"] = ("Fictional data notice: Saltmarsh Café & Kitchen is not a real business. Every receipt in this workbook is "
                "synthetic, generated with a fixed random seed for a portfolio sample. It is not client data.")
    ws["B5"].font, ws["B5"].fill, ws["B5"].alignment = font(11, True, "8A3221"), fill(CORAL_TINT), Alignment(wrap_text=True, vertical="center", indent=1)
    ws.row_dimensions[5].height = 36
    k = s.kpis
    rows = [
        ("The question", "What sells, which days and hours are busiest (for planning staff), and are the Thursday to Saturday suppers worth it?"),
        ("The data", f"Twelve monthly CSV exports from two till systems (the till changed on 1 July 2025): {counts['Raw rows read']:,} raw rows, "
                     f"{counts['Clean rows']:,} clean sales lines, {k['orders']:,} orders over {k['trading_days']} trading days."),
        ("", ""),
        ("Sheet", "What it shows"),
        ("Dashboard", "One page: KPIs, five charts, the busy-hours heat map and what the owner should do. Prints on one landscape A4 page."),
        ("Summary", "The tables behind every chart, with month-on-month change, weekday and hourly averages and every product ranked."),
        ("Clean data", "One row per product per receipt, as an Excel table: filter it, sort it or build your own pivot tables from it."),
        ("Raw data", "All twelve exports exactly as received, one after another. Lines with a problem are shaded, with the problem named."),
        ("Cleaning log", "Every cleaning step with the number of rows it touched, what the mess would have cost, and the checks run."),
        ("", ""),
        ("Definitions", ""),
        ("Net sales", "Sum of all line totals, so refunds (negative lines) are already taken off. Prices include VAT."),
        ("Order", "A receipt with at least one item sold. Refund receipts are not counted as orders."),
        ("Average order", "Sales on orders divided by the number of orders."),
        ("Supper", "Bills paid from 18:00, Thursday to Saturday. Everything else is daytime."),
        ("Trading day", "A day the café was open. It closed on 1 January, 24 January (Storm Éowyn) and 25-26 December."),
        ("", ""),
        ("How it was built", "Python (pandas and openpyxl). The data is generated, cleaned and checked, and this workbook is written, by one "
                             "command: python build.py. See the README in the project folder."),
        ("Prepared by", "Marcal Soteras, data analyst, Dundalk."),
    ]
    for i, (a, b) in enumerate(rows):
        r = 7 + i
        ca, cb = ws.cell(r, 2, a), ws.cell(r, 3, b)
        heading = a in ("Sheet", "Definitions")
        ca.font = font(11, True, SEA_DARK if not heading else "FFFFFF")
        cb.font = font(11, heading, "FFFFFF" if heading else INK)
        cb.alignment = Alignment(wrap_text=True, vertical="top")
        ca.alignment = Alignment(vertical="top", indent=1 if heading else 0)
        if heading:
            ca.fill = cb.fill = fill(SEA)


def build_workbook(path: Path, files: dict, clean: pd.DataFrame, log, s: Summary, findings: list[dict],
                   impact: dict, checks: list[tuple[str, bool]]) -> None:
    wb = Workbook()
    readme = wb.active
    readme.title = "Read me"
    dashboard = wb.create_sheet("Dashboard")
    summary = wb.create_sheet("Summary")
    clean_ws = wb.create_sheet("Clean data")
    raw_ws = wb.create_sheet("Raw data")
    log_ws = wb.create_sheet("Cleaning log")

    build_readme(readme, s, log.counts)
    pos = build_summary(summary, s)
    build_dashboard(dashboard, summary, s, pos, findings, log.counts, impact)
    build_clean(clean_ws, clean)
    build_raw(raw_ws, files, log.row_issues)
    build_log(log_ws, log.counts, impact, checks)

    tab_colors = {"Read me": SAND_DEEP, "Dashboard": SEA, "Summary": "6E9A90", "Clean data": "6E9A90",
                  "Raw data": CORAL, "Cleaning log": CORAL}
    for ws in wb.worksheets:
        ws.sheet_properties.tabColor = tab_colors[ws.title]
        ws.sheet_view.tabSelected = ws.title == "Dashboard"
    wb.active = wb.sheetnames.index("Dashboard")
    wb.properties.title = "Saltmarsh Café & Kitchen sales dashboard 2025 (synthetic data)"
    wb.properties.creator = "Marcal Soteras"
    wb.properties.description = "Portfolio sample. Fictional business, synthetic data."
    # A fixed timestamp keeps rebuilds byte-for-byte comparable apart from the zip metadata.
    wb.properties.created = wb.properties.modified = BUILD_STAMP
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    _recompress(path)


def _recompress(path: Path) -> None:
    """Re-zip at the highest compression level (about a tenth smaller) with fixed timestamps.

    openpyxl writes the save time into docProps/core.xml and into every zip entry. Pinning both
    makes the build reproducible: the same data always gives a byte-identical workbook, so git
    only sees a change when the content changes.
    """
    stamp = BUILD_STAMP.strftime("%Y-%m-%dT%H:%M:%SZ")
    tmp = path.with_suffix(".tmp")
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "docProps/core.xml":
                data = re.sub(rb"(<dcterms:modified[^>]*>)[^<]*", rb"\g<1>" + stamp.encode(), data)
            entry = zipfile.ZipInfo(item.filename, date_time=BUILD_STAMP.timetuple()[:6])
            entry.external_attr = item.external_attr
            dst.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    tmp.replace(path)
