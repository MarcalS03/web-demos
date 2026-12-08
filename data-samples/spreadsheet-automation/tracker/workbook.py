"""Build the Tidewell job tracker workbook with openpyxl.

Unlike a static report, this workbook works on its own after it is delivered: the office types
jobs into the Jobs sheet and every price, VAT figure, payment flag and the whole Weekly report are
live Excel formulas. Python only lays the workbook out and types in the sample jobs.

Features a client would ask for, and where they are:
- XLOOKUP: each job's fixed fee, included hours and hourly rate come from the Price list sheet.
- SUMIFS / COUNTIFS: every number on the Weekly report sheet.
- Data validation: dropdowns for town, engineer, job type, status and report week; number and
  date checks; job numbers must be unique; a payment cannot be dated before its invoice.
- Conditional formatting: overdue rows red, unsent invoices amber, cancellations greyed out,
  paid flags green, data bars on the report.
- Named ranges (JobNet, JobWeek, VATRate...) so the formulas read like sentences.
- A native bar chart of the last eight weeks, drawn from formula cells.
"""

from __future__ import annotations

import datetime as dt
import re
import zipfile
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties
from openpyxl.drawing.text import Font as DrawingFont
from openpyxl.formatting.rule import DataBarRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

from .business import (
    BUSINESS_NAME,
    DEFAULT_REPORT_WEEK,
    ENGINEERS,
    INVOICE_WITHIN_DAYS,
    JOB_TYPES,
    JOBS_FIRST_ROW,
    JOBS_HEADER_ROW,
    JOBS_LAST_ROW,
    PAYMENT_TERMS_DAYS,
    PRICE_LIST,
    SEASON_START,
    STATUSES,
    TOWNS,
    VAT_RATE,
    WEEKS_IN_PICKER,
)
from .generate import Job
from .reference import AGE_BUCKETS, TREND_WEEKS

# Fixed "created" and "modified" stamp, so the same data always gives a byte-identical file.
BUILD_STAMP = dt.datetime(2026, 12, 7, 8, 0, 0)

# Tidewell palette, from the trades site and the data clean-up report.
NAVY, NAVY_2, ORANGE, ORANGE_TEXT = "0B2545", "13315C", "CC4A0A", "B53F09"
MIST, PAPER, LINE, TEXT, MUTED = "E7EEF8", "F7F8FA", "D9DEE6", "33445E", "5A6B85"
AUTO_FILL, BAD, BAD_BG, WARN_BG, GOOD, GOOD_BG = "EEF3FA", "B42318", "FDECEA", "FFF1E0", "2B8A3E", "E8F5EC"
FONT = "Calibri"

DATE = "dd/mm/yyyy"
WEEK = "ddd d mmm yyyy"
DAY = "d mmm yyyy"  # short enough for a 15-wide column: a date that does not fit shows ####
EUR = '"€"#,##0.00'
EUR0 = '"€"#,##0'
HOURS = "0.0#"  # 9.5 and 54.25 both shown in full

# ---------------------------------------------------------------------------
# Jobs sheet layout: (header, width, kind, named range). kind "in" = typed by the office.
# ---------------------------------------------------------------------------
JOB_COLUMNS = [
    ("Job no", 10, "in", "JobNo"),
    ("Date", 11.5, "in", "JobDate"),
    ("Customer", 25, "in", "JobCustomer"),
    ("Town", 15, "in", "JobTown"),
    ("Engineer", 16, "in", "JobEngineer"),
    ("Job type", 27, "in", "JobType"),
    ("Hours", 7.5, "in", "JobHours"),
    ("Materials €", 11.5, "in", "JobMaterials"),
    ("Status", 10.5, "in", "JobStatus"),
    ("Invoiced", 11.5, "in", "JobInvoiced"),
    ("Paid", 11.5, "in", "JobPaid"),
    ("Week of", 11.5, "auto", "JobWeek"),
    ("Net €", 11, "auto", "JobNet"),
    ("VAT €", 9.5, "auto", "JobVAT"),
    ("Total €", 11, "auto", "JobTotal"),
    ("Due", 11.5, "auto", "JobDue"),
    ("Days overdue", 9, "auto", "JobDaysOverdue"),
    ("Payment", 17, "auto", "JobPayment"),
]
COL = {name: chr(ord("A") + i) for i, (_, _, _, name) in enumerate(JOB_COLUMNS)}


def job_formulas(r: int) -> dict[str, str]:
    """The worked-out columns of Jobs row r. Blank rows stay blank."""
    xl = "_xlfn.XLOOKUP"  # the prefix Excel stores for functions newer than Excel 2007
    return {
        "L": f'=IF($B{r}="","",$B{r}-WEEKDAY($B{r},3))',
        "M": (
            f'=IF(OR($A{r}="",$I{r}<>"Done"),"",ROUND({xl}($F{r},PriceJobType,PriceFixed)'
            f"+MAX(0,N($G{r})-{xl}($F{r},PriceJobType,PriceIncluded))*{xl}($F{r},PriceJobType,PriceHourly)"
            f"+N($H{r}),2))"
        ),
        "N": f'=IF($M{r}="","",ROUND($M{r}*VATRate,2))',
        "O": f'=IF($M{r}="","",$M{r}+$N{r})',
        "P": f'=IF(OR($J{r}="",$M{r}=""),"",$J{r}+PaymentTerms)',
        "Q": (
            f'=IF(OR($I{r}<>"Done",$B{r}>AsOf,$J{r}="",$J{r}>AsOf),"",'
            f'IF(AND($K{r}<>"",$K{r}<=AsOf),"",MAX(0,AsOf-$P{r})))'
        ),
        "R": (
            f'=IF(OR($I{r}<>"Done",$B{r}>AsOf),"",'
            f'IF(OR($J{r}="",$J{r}>AsOf),IF(AsOf-$B{r}>InvoiceWithin,"Invoice to send",""),'
            f'IF(AND($K{r}<>"",$K{r}<=AsOf),"Paid",'
            f'IF($Q{r}>0,"Overdue "&$Q{r}&IF($Q{r}=1," day"," days"),"Not due yet"))))'
        ),
    }


# ---------------------------------------------------------------------------
# Small style helpers
# ---------------------------------------------------------------------------


def fill(color: str) -> PatternFill:
    return PatternFill("solid", start_color=color, end_color=color)


def font(size=11, bold=False, color=TEXT, italic=False) -> Font:
    return Font(name=FONT, size=size, bold=bold, color=color, italic=italic)


def side(color=LINE) -> Side:
    return Side(style="thin", color=color)


BOX = Border(left=side(), right=side(), top=side(), bottom=side())
UNDER = Border(bottom=Side(style="medium", color=NAVY))
TOP = Border(top=Side(style="thin", color=NAVY))
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="center")


def name(wb: Workbook, key: str, ref: str) -> None:
    wb.defined_names[key] = DefinedName(key, attr_text=ref)


def title(ws, text: str, sub: str | None = None) -> None:
    ws["A1"] = text
    ws["A1"].font = font(18, True, NAVY)
    ws.row_dimensions[1].height = 30
    if sub:
        ws["A2"] = sub
        ws["A2"].font = font(10.5, False, MUTED)


# ---------------------------------------------------------------------------
# Sheets
# ---------------------------------------------------------------------------


def _price_list(wb: Workbook) -> None:
    ws = wb.create_sheet("Price list")
    title(
        ws,
        "Price list",
        "Prices ex VAT. A job is charged: fixed fee + hours beyond those included x hourly rate + materials. "
        "Change a price here and every job re-prices itself.",
    )
    headers = ["Job type", "Fixed fee €", "Hours included", "€ per extra hour", "Note"]
    for c, h in enumerate(headers, 1):
        cell = ws.cell(4, c, h)
        cell.font, cell.fill, cell.alignment = (
            font(10.5, True, "FFFFFF"),
            fill(NAVY),
            Alignment(vertical="center", wrap_text=True),
        )
    first = 5
    for i, s in enumerate(PRICE_LIST):
        r = first + i
        for c, v in enumerate([s.job_type, s.fixed_fee, s.hours_included, s.hourly_rate, s.note], 1):
            cell = ws.cell(r, c, v)
            cell.border = BOX
            cell.font = font(11)
        ws.cell(r, 2).number_format = EUR
        ws.cell(r, 3).number_format = "0.0"
        ws.cell(r, 4).number_format = EUR
        ws.cell(r, 5).font = font(10, False, MUTED)
    last = first + len(PRICE_LIST) - 1
    for key, col in [("PriceJobType", "A"), ("PriceFixed", "B"), ("PriceIncluded", "C"), ("PriceHourly", "D")]:
        name(wb, key, f"'Price list'!${col}${first}:${col}${last}")
    for col, w in zip("ABCDE", [30, 13, 15, 16, 52], strict=True):
        ws.column_dimensions[col].width = w
    ws.row_dimensions[4].height = 30
    ws.freeze_panes = "A5"


def _settings(wb: Workbook) -> None:
    ws = wb.create_sheet("Settings")
    title(
        ws,
        "Settings and lists",
        "The blue cells are the business's rules. The lists feed the dropdowns on the other sheets.",
    )
    rows = [
        ("VAT rate", VAT_RATE, "0.0%", "VATRate", "Irish reduced rate for repair and maintenance work"),
        (
            "Payment terms (days)",
            PAYMENT_TERMS_DAYS,
            "0",
            "PaymentTerms",
            "An invoice is due this many days after it is sent",
        ),
        (
            "Invoice within (days)",
            INVOICE_WITHIN_DAYS,
            "0",
            "InvoiceWithin",
            "Finished work with no invoice after this is flagged",
        ),
        (
            "First week in the picker",
            SEASON_START,
            WEEK,
            "SeasonStart",
            "A Monday; the week list below counts on from it",
        ),
    ]
    for i, (label, value, fmt, key, note) in enumerate(rows):
        r = 4 + i
        ws.cell(r, 1, label).font = font(11, True, NAVY)
        cell = ws.cell(r, 2, value)
        cell.number_format, cell.fill, cell.border, cell.font = fmt, fill(MIST), BOX, font(11, True, NAVY)
        ws.cell(r, 3, note).font = font(10, False, MUTED)
        name(wb, key, f"Settings!$B${r}")

    head = 10
    lists = [
        ("A", "Engineers", ENGINEERS, "ListEngineers"),
        ("B", "Towns", TOWNS, "ListTowns"),
        ("C", "Status", STATUSES, "ListStatus"),
    ]
    for col, header, values, key in lists:
        cell = ws[f"{col}{head}"]
        cell.value, cell.font, cell.fill = header, font(10.5, True, "FFFFFF"), fill(NAVY)
        for i, v in enumerate(values):
            c = ws[f"{col}{head + 1 + i}"]
            c.value, c.border = v, BOX
        name(wb, key, f"Settings!${col}${head + 1}:${col}${head + len(values)}")
    cell = ws[f"D{head}"]
    cell.value, cell.font, cell.fill = "Report weeks", font(10.5, True, "FFFFFF"), fill(NAVY)
    for i in range(WEEKS_IN_PICKER):
        c = ws[f"D{head + 1 + i}"]
        c.value = "=SeasonStart" if i == 0 else f"=D{head + i}+7"
        c.number_format, c.border = WEEK, BOX
    name(wb, "ListWeeks", f"Settings!$D${head + 1}:$D${head + WEEKS_IN_PICKER}")
    ws[f"E{head + 1}"] = (
        "Add a name to a list (just below the last one) and widen its named range in Formulas > Name Manager."
    )
    ws[f"E{head + 1}"].font = font(10, False, MUTED)
    for col, w in zip("ABCDE", [26, 18, 34, 20, 40], strict=True):
        ws.column_dimensions[col].width = w


def _jobs(wb: Workbook, jobs: list[Job]) -> None:
    ws = wb.create_sheet("Jobs")
    ws["A1"] = "Jobs"
    ws["A1"].font = font(18, True, NAVY)
    ws.row_dimensions[1].height = 30
    ws["A2"] = "Type each new job in the next empty row. The blue columns fill themselves. Payment flags are as of"
    ws["A2"].font = font(10.5, False, MUTED)
    ws["H2"] = "=AsOf"
    ws["H2"].number_format, ws["H2"].font = WEEK, font(10.5, True, NAVY)
    ws.merge_cells("H2:I2")
    ws["J2"] = "(the end of the week picked on the Weekly report)."
    ws["J2"].font = font(10.5, False, MUTED)
    ws["A3"], ws["L3"] = "TYPED BY THE OFFICE", "WORKED OUT BY THE SHEET"
    for ref, color in [("A3", NAVY), ("L3", ORANGE_TEXT)]:
        ws[ref].font = font(9, True, color)
    for c in range(1, 12):
        ws.cell(3, c).border = Border(bottom=Side(style="medium", color=NAVY))
    for c in range(12, 19):
        ws.cell(3, c).border = Border(bottom=Side(style="medium", color=ORANGE))

    for c, (header, width, kind, key) in enumerate(JOB_COLUMNS, 1):
        cell = ws.cell(JOBS_HEADER_ROW, c, header)
        cell.font = font(10.5, True, "FFFFFF")
        cell.fill = fill(NAVY if kind == "in" else NAVY_2)
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        letter = cell.column_letter
        ws.column_dimensions[letter].width = width
        name(wb, key, f"Jobs!${letter}${JOBS_FIRST_ROW}:${letter}${JOBS_LAST_ROW}")
    ws.row_dimensions[JOBS_HEADER_ROW].height = 30

    formats = {
        "B": DATE,
        "G": HOURS,
        "H": EUR,
        "J": DATE,
        "K": DATE,
        "L": DATE,
        "M": EUR,
        "N": EUR,
        "O": EUR,
        "P": DATE,
        "Q": "0",
    }
    auto_fill = fill(AUTO_FILL)
    for i in range(JOBS_LAST_ROW - JOBS_FIRST_ROW + 1):
        r = JOBS_FIRST_ROW + i
        if i < len(jobs):
            j = jobs[i]
            values = [
                j.job_no,
                j.date,
                j.customer,
                j.town,
                j.engineer,
                j.job_type,
                j.hours,
                j.materials,
                j.status,
                j.invoiced,
                j.paid,
            ]
            for c, v in enumerate(values, 1):
                if v is not None:
                    ws.cell(r, c, v)
        for col, formula in job_formulas(r).items():
            cell = ws[f"{col}{r}"]
            cell.value, cell.fill = formula, auto_fill
        for col, fmt in formats.items():
            ws[f"{col}{r}"].number_format = fmt
    ws.freeze_panes = ws.cell(JOBS_FIRST_ROW, 2)
    ws.auto_filter.ref = f"A{JOBS_HEADER_ROW}:R{JOBS_LAST_ROW}"

    first, last = JOBS_FIRST_ROW, JOBS_LAST_ROW

    def dv(**kw) -> DataValidation:
        v = DataValidation(showErrorMessage=True, allow_blank=True, **kw)
        ws.add_data_validation(v)
        return v

    for col, src, what in [
        ("D", "ListTowns", "town"),
        ("E", "ListEngineers", "engineer"),
        ("F", "PriceJobType", "job type"),
        ("I", "ListStatus", "status"),
    ]:
        v = dv(type="list", formula1=f"={src}", errorTitle=f"Pick a {what}", error=f"Choose a {what} from the list.")
        v.add(f"{col}{first}:{col}{last}")
    v = dv(
        type="custom",
        formula1=f"=COUNTIF(JobNo,A{first})=1",
        errorTitle="Job number already used",
        error="Every job needs its own job number.",
    )
    v.add(f"A{first}:A{last}")
    v = dv(
        type="decimal",
        operator="between",
        formula1="0",
        formula2="16",
        errorTitle="Hours on site",
        error="Hours on site for this visit: a number from 0 to 16.",
    )
    v.add(f"G{first}:G{last}")
    v = dv(
        type="decimal",
        operator="greaterThanOrEqual",
        formula1="0",
        errorTitle="Materials",
        error="Materials in euro, ex VAT: 0 or more.",
    )
    v.add(f"H{first}:H{last}")
    v = dv(
        type="date",
        operator="between",
        formula1="DATE(2020,1,1)",
        formula2="DATE(2035,12,31)",
        errorTitle="Date",
        error="Type a date, for example 07/12/2026.",
    )
    v.add(f"B{first}:B{last}")
    v.add(f"J{first}:J{last}")
    v = dv(
        type="custom",
        formula1=f'=AND(ISNUMBER(K{first}),J{first}<>"",K{first}>=J{first})',
        errorTitle="Paid date",
        error="A payment date must be on or after the invoice date.",
    )
    v.add(f"K{first}:K{last}")

    ref = f"A{first}:R{last}"
    cf = ws.conditional_formatting
    cf.add(
        ref, FormulaRule(formula=[f'$I{first}="Cancelled"'], font=Font(color="98A2B3", italic=True), stopIfTrue=True)
    )
    cf.add(ref, FormulaRule(formula=[f"AND(ISNUMBER($Q{first}),$Q{first}>0)"], fill=fill(BAD_BG), font=Font(color=BAD)))
    cf.add(ref, FormulaRule(formula=[f'$R{first}="Invoice to send"'], fill=fill(WARN_BG), font=Font(color=ORANGE_TEXT)))
    cf.add(f"R{first}:R{last}", FormulaRule(formula=[f'$R{first}="Paid"'], font=Font(color=GOOD, bold=True)))
    cf.add(f"R{first}:R{last}", FormulaRule(formula=[f'LEFT($R{first},7)="Overdue"'], font=Font(color=BAD, bold=True)))
    cf.add(
        f"R{first}:R{last}",
        FormulaRule(formula=[f'$R{first}="Invoice to send"'], font=Font(color=ORANGE_TEXT, bold=True)),
    )
    cf.add(f"G{first}:G{last}", FormulaRule(formula=[f'AND($I{first}="Done",$G{first}="")'], fill=fill(WARN_BG)))


def _chart_text(size=900, color=MUTED) -> RichText:
    cp = CharacterProperties(sz=size, solidFill=color, latin=DrawingFont(typeface=FONT))
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=cp), endParaRPr=cp)])


def _report(wb: Workbook) -> None:
    ws = wb.create_sheet("Weekly report")
    ws.sheet_view.showGridLines = False
    widths = {"A": 2.5, "B": 27, "C": 15, "D": 15, "E": 15, "F": 15, "G": 3, "H": 18, "I": 15, "J": 15}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w

    ws["B1"] = f"{BUSINESS_NAME} · weekly report"
    ws["B1"].font = font(20, True, NAVY)
    ws.row_dimensions[1].height = 34
    ws["B2"] = "Every number on this sheet is a formula over the Jobs sheet. Pick a week in the orange cell."
    ws["B2"].font = font(10.5, False, MUTED)

    ws["B3"] = "Week starting"
    ws["B3"].font = font(12, True, NAVY)
    ws["B3"].alignment = Alignment(horizontal="right", vertical="center")
    c = ws["C3"]
    c.value, c.number_format = DEFAULT_REPORT_WEEK, WEEK
    c.font, c.fill, c.alignment = font(12, True, NAVY), fill(WARN_BG), CENTER
    c.border = Border(*(Side(style="medium", color=ORANGE),) * 4)
    ws.merge_cells("C3:D3")
    ws["E3"] = "to"
    ws["E3"].alignment = CENTER
    ws["F3"] = "=ReportWeek+6"
    ws["F3"].number_format, ws["F3"].font, ws["F3"].alignment = DAY, font(12, True, NAVY), CENTER
    ws["H3"] = "Figures as of"
    ws["H3"].alignment = Alignment(horizontal="right", vertical="center")
    ws["I3"] = "=MIN(ReportWeek+6,TODAY())"
    ws["I3"].number_format, ws["I3"].font = DAY, font(12, True, NAVY)
    ws.merge_cells("I3:J3")
    ws.row_dimensions[3].height = 24
    name(wb, "ReportWeek", "'Weekly report'!$C$3")
    name(wb, "WeekEnd", "'Weekly report'!$F$3")
    name(wb, "AsOf", "'Weekly report'!$I$3")
    v = DataValidation(
        type="list",
        formula1="=ListWeeks",
        showErrorMessage=True,
        errorTitle="Pick a week",
        error="Choose a Monday from the list.",
        promptTitle="Report week",
        prompt="Pick the Monday the week starts on.",
        showInputMessage=True,
    )
    ws.add_data_validation(v)
    v.add("C3")

    kpis = [
        ("Jobs done", '=COUNTIFS(JobWeek,ReportWeek,JobStatus,"Done")', "0"),
        ("Hours on site", '=SUMIFS(JobHours,JobWeek,ReportWeek,JobStatus,"Done")', HOURS),
        ("Work done (net)", "=SUMIFS(JobNet,JobWeek,ReportWeek)", EUR0),
        ("Invoiced (incl. VAT)", '=SUMIFS(JobTotal,JobInvoiced,">="&ReportWeek,JobInvoiced,"<="&WeekEnd)', EUR0),
        ("Paid in", '=SUMIFS(JobTotal,JobPaid,">="&ReportWeek,JobPaid,"<="&WeekEnd)', EUR0),
        ("Unpaid", '=SUMIFS(JobTotal,JobDaysOverdue,">=0")', EUR0),
        ("Overdue", '=SUMIFS(JobTotal,JobDaysOverdue,">0")', EUR0),
        ("Jobs to invoice", '=COUNTIF(JobPayment,"Invoice to send")', "0"),
    ]
    kpi_cols = ["B", "C", "D", "E", "F", "H", "I", "J"]
    for (label, formula, fmt), col in zip(kpis, kpi_cols, strict=True):
        top, val = ws[f"{col}5"], ws[f"{col}6"]
        bad = label in ("Overdue", "Jobs to invoice")
        accent = BAD if label == "Overdue" else ORANGE_TEXT if label == "Jobs to invoice" else NAVY
        top.value, top.font = label.upper(), font(8.5, True, MUTED)
        top.border = Border(top=Side(style="thick", color=accent), left=side(), right=side())
        top.alignment = Alignment(vertical="bottom", wrap_text=True)
        val.value, val.number_format = formula, fmt
        val.font = font(16, True, accent if bad else NAVY)
        val.border = Border(bottom=side(), left=side(), right=side())
        val.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[5].height = 24
    ws.row_dimensions[6].height = 30

    def section(ref: str, text: str) -> None:
        ws[ref] = text
        ws[ref].font = font(13, True, NAVY)

    def header(row: int, cols: list[str], labels: list[str]) -> None:
        for col, label in zip(cols, labels, strict=True):
            cell = ws[f"{col}{row}"]
            cell.value, cell.font, cell.border = label, font(9, True, MUTED), UNDER
            cell.alignment = Alignment(horizontal="left" if col in ("B", "H") else "right")

    # By engineer
    section("B8", "By engineer")
    header(9, ["B", "C", "D", "E", "F"], ["ENGINEER", "JOBS", "HOURS", "NET €", "AVERAGE JOB"])
    r0 = 10
    for i, eng in enumerate(ENGINEERS):
        r = r0 + i
        ws[f"B{r}"] = eng
        ws[f"C{r}"] = f'=COUNTIFS(JobWeek,ReportWeek,JobStatus,"Done",JobEngineer,$B{r})'
        ws[f"D{r}"] = f'=SUMIFS(JobHours,JobWeek,ReportWeek,JobStatus,"Done",JobEngineer,$B{r})'
        ws[f"E{r}"] = f"=SUMIFS(JobNet,JobWeek,ReportWeek,JobEngineer,$B{r})"
        ws[f"F{r}"] = f"=IF(C{r}=0,0,E{r}/C{r})"
    rt = r0 + len(ENGINEERS)
    ws[f"B{rt}"] = "Total"
    for col in "CDE":
        ws[f"{col}{rt}"] = f"=SUM({col}{r0}:{col}{rt - 1})"
    ws[f"F{rt}"] = f"=IF(C{rt}=0,0,E{rt}/C{rt})"
    _table_style(ws, r0, rt, "BCDEF", {"C": "0", "D": HOURS, "E": EUR0, "F": EUR0})
    ws.conditional_formatting.add(
        f"E{r0}:E{rt - 1}", DataBarRule(start_type="num", start_value=0, end_type="max", color="9DB4D6", showValue=True)
    )

    # Unpaid invoices by age
    section("H8", "Unpaid invoices by age")
    header(9, ["H", "I", "J"], ["DAYS OVERDUE", "INVOICES", "TOTAL €"])
    for i, (label, lo, hi) in enumerate(AGE_BUCKETS):
        r = r0 + i
        ws[f"H{r}"] = label
        if hi is None:
            crit = f'JobDaysOverdue,">={lo}"'
        else:
            crit = f'JobDaysOverdue,">={lo}",JobDaysOverdue,"<={hi}"'
        ws[f"I{r}"] = f"=COUNTIFS({crit})"
        ws[f"J{r}"] = f"=SUMIFS(JobTotal,{crit})"
    ra = r0 + len(AGE_BUCKETS)
    ws[f"H{ra}"] = "Total unpaid"
    ws[f"I{ra}"] = f"=SUM(I{r0}:I{ra - 1})"
    ws[f"J{ra}"] = f"=SUM(J{r0}:J{ra - 1})"
    _table_style(ws, r0, ra, "HIJ", {"I": "0", "J": EUR0})
    ws.conditional_formatting.add(
        f"H{r0 + 2}:J{r0 + 3}", FormulaRule(formula=[f"$I{r0 + 2}>0"], font=Font(color=BAD, bold=True))
    )

    # By job type
    section("B16", "By job type")
    header(17, ["B", "C", "D"], ["JOB TYPE", "JOBS", "NET €"])
    t0 = 18
    for i, jt in enumerate(JOB_TYPES):
        r = t0 + i
        ws[f"B{r}"] = jt
        ws[f"C{r}"] = f'=COUNTIFS(JobWeek,ReportWeek,JobStatus,"Done",JobType,$B{r})'
        ws[f"D{r}"] = f"=SUMIFS(JobNet,JobWeek,ReportWeek,JobType,$B{r})"
    tt = t0 + len(JOB_TYPES)
    ws[f"B{tt}"] = "Total"
    ws[f"C{tt}"] = f"=SUM(C{t0}:C{tt - 1})"
    ws[f"D{tt}"] = f"=SUM(D{t0}:D{tt - 1})"
    _table_style(ws, t0, tt, "BCD", {"C": "0", "D": EUR0})
    ws.conditional_formatting.add(
        f"D{t0}:D{tt - 1}", DataBarRule(start_type="num", start_value=0, end_type="max", color="9DB4D6", showValue=True)
    )

    # Last eight weeks
    section("H16", "Last 8 weeks")
    header(17, ["H", "I", "J"], ["WEEK STARTING", "JOBS", "NET €"])
    w0 = 18
    for k in range(TREND_WEEKS):
        r = w0 + k
        back = TREND_WEEKS - 1 - k
        ws[f"H{r}"] = f"=ReportWeek-{7 * back}" if back else "=ReportWeek"
        ws[f"I{r}"] = f'=COUNTIFS(JobWeek,$H{r},JobStatus,"Done")'
        ws[f"J{r}"] = f"=SUMIFS(JobNet,JobWeek,$H{r})"
    wl = w0 + TREND_WEEKS - 1
    _table_style(ws, w0, wl, "HIJ", {"H": "d mmm", "I": "0", "J": EUR0}, total=False)
    for col in "HIJ":
        ws[f"{col}{wl}"].font = font(11, True, ORANGE_TEXT)

    chart = BarChart()
    chart.type, chart.grouping, chart.gapWidth = "col", "clustered", 45
    chart.add_data(Reference(ws, min_col=10, min_row=w0, max_row=wl), titles_from_data=False)
    chart.set_categories(Reference(ws, min_col=8, min_row=w0, max_row=wl))
    chart.legend, chart.title, chart.style = None, None, 2
    series = chart.series[0]
    series.graphicalProperties = GraphicalProperties(solidFill=NAVY_2)
    series.graphicalProperties.line = LineProperties(noFill=True)
    series.dLbls = DataLabelList(showVal=True, numFmt='"€"#,##0', txPr=_chart_text(800, MUTED))
    for flag in ("showSerName", "showCatName", "showLegendKey", "showPercent"):
        setattr(series.dLbls, flag, False)
    chart.y_axis.numFmt = '"€"#,##0'
    chart.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill=LINE))
    chart.y_axis.delete = False
    chart.x_axis.delete = False
    chart.x_axis.number_format = "d mmm"
    chart.y_axis.txPr = _chart_text()
    chart.x_axis.txPr = _chart_text()
    chart.height, chart.width = 6.6, 16.5
    ws.add_chart(chart, "B27")
    ws["B26"] = "Work done each week (net €), last 8 weeks"
    ws["B26"].font = font(13, True, NAVY)

    ws.print_area = "A1:J41"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def _table_style(ws, first: int, last: int, cols: str, formats: dict[str, str], total: bool = True) -> None:
    for r in range(first, last + 1):
        is_total = total and r == last
        for col in cols:
            cell = ws[f"{col}{r}"]
            cell.number_format = formats.get(col, "General")
            cell.font = font(11, is_total, NAVY if is_total else TEXT)
            cell.border = TOP if is_total else Border(bottom=side())
            if col not in ("B", "H") or formats.get(col) == "d mmm":
                cell.alignment = Alignment(horizontal="right")


def _start_here(wb: Workbook) -> None:
    ws = wb.create_sheet("Start here", 0)
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 2.5
    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 92
    ws["B1"] = f"{BUSINESS_NAME} · job tracker"
    ws["B1"].font = font(20, True, NAVY)
    ws.row_dimensions[1].height = 34
    ws["B2"] = (
        "Fictional business, synthetic data. Tidewell is the made-up plumber from a portfolio demo, and every job, "
        "customer and payment here was generated by a script. None of it is client data."
    )
    ws["B2"].font = font(10.5, True, ORANGE_TEXT)
    ws.merge_cells("B2:C2")
    ws["B2"].alignment = WRAP
    ws.row_dimensions[2].height = 30

    blocks = [
        (
            "What it does",
            [
                (
                    "Prices every job",
                    "Type the job type and hours; XLOOKUP pulls the fee and rates from the Price list, "
                    "then net, VAT (13.5%) and total work themselves out.",
                ),
                (
                    "Chases money",
                    "The Payment column says Paid, Not due yet, Overdue N days, or Invoice to send when "
                    "finished work has gone 2 days without an invoice. Overdue rows turn red and unsent ones amber.",
                ),
                (
                    "Writes the weekly report",
                    "The Weekly report sheet is SUMIFS and COUNTIFS formulas. Pick a week in its "
                    "orange cell and every figure, table and the chart update.",
                ),
            ],
        ),
        (
            "How to use it",
            [
                (
                    "1. Add a job",
                    "On the Jobs sheet, type in the next empty row: job number, date, customer, then pick "
                    "the town, engineer, job type and status from the dropdowns.",
                ),
                ("2. When the work is done", "Set Status to Done and type the hours on site and materials (ex VAT)."),
                ("3. Invoices and payments", "Type the date the invoice went out, and the date the money came in."),
                ("4. Monday morning", "Open the Weekly report and pick last week."),
            ],
        ),
        (
            "Colour key",
            [
                ("White columns", "Typed by the office. Dropdowns and checks stop typing mistakes."),
                ("Blue columns", "Formulas. Do not type over them; they are filled down to row 1,004."),
                ("Red row", "Invoice overdue."),
                ("Amber row", "Work done, invoice not sent."),
                ("Grey italic row", "Cancelled job, not charged."),
            ],
        ),
        (
            "Sheets",
            [
                (
                    "Weekly report",
                    "The week's numbers, by engineer and job type, unpaid invoices by age, and 8 weeks of trend.",
                ),
                ("Jobs", "The job log. One row per visit."),
                ("Price list", "Fees and rates ex VAT. Change a price and every job re-prices."),
                ("Settings", "VAT rate, payment terms, the invoice deadline, and the lists behind the dropdowns."),
            ],
        ),
        (
            "Good to know",
            [
                (
                    "Excel version",
                    "Uses XLOOKUP: Excel 2021, Microsoft 365, Excel for the web or Google Sheets. "
                    "For Excel 2016 or 2019, swap each XLOOKUP(x, list, values) for INDEX(values, MATCH(x, list, 0)).",
                ),
                (
                    "Google Sheets",
                    "File > Import keeps the formulas, dropdowns and colours. The Apps Script in the "
                    "sample's apps-script folder then adds a Tidewell tools menu.",
                ),
                (
                    "Capacity",
                    "Formulas and named ranges run to row 1,004 (1,000 jobs). Extend them by filling the blue "
                    "columns down and widening the Job... ranges in Formulas > Name Manager.",
                ),
            ],
        ),
    ]
    r = 4
    for heading, items in blocks:
        ws[f"B{r}"] = heading
        ws[f"B{r}"].font = font(13, True, NAVY)
        ws[f"B{r}"].border = UNDER
        ws[f"C{r}"].border = UNDER
        r += 1
        for label, text in items:
            ws[f"B{r}"] = label
            ws[f"B{r}"].font = font(11, True, TEXT)
            ws[f"B{r}"].alignment = Alignment(vertical="top")
            ws[f"C{r}"] = text
            ws[f"C{r}"].alignment = WRAP
            ws[f"C{r}"].font = font(11)
            if label in ("Red row", "Amber row", "Blue columns", "Grey italic row"):
                ws[f"B{r}"].fill = fill(
                    {"Red row": BAD_BG, "Amber row": WARN_BG, "Blue columns": AUTO_FILL, "Grey italic row": PAPER}[
                        label
                    ]
                )
            ws.row_dimensions[r].height = 30 if len(text) > 90 else 16
            r += 1
        r += 1


def build_workbook(path: Path, jobs: list[Job]) -> None:
    wb = Workbook()
    wb.remove(wb.active)
    _report(wb)
    _jobs(wb, jobs)
    _price_list(wb)
    _settings(wb)
    _start_here(wb)
    wb._sheets = [wb[n] for n in ["Start here", "Weekly report", "Jobs", "Price list", "Settings"]]
    for ws in wb.worksheets:
        ws.sheet_view.tabSelected = ws.title == "Weekly report"
        ws.sheet_properties.tabColor = {"Start here": ORANGE, "Weekly report": NAVY}.get(ws.title, "9DB4D6")
    wb.active = wb.sheetnames.index("Weekly report")
    # openpyxl does not store calculated values, so ask Excel to calculate everything on open.
    wb.calculation.fullCalcOnLoad = True
    wb.properties.title = "Tidewell Plumbing & Heating job tracker (synthetic data)"
    wb.properties.creator = "Marcal Soteras"
    wb.properties.description = "Portfolio sample. Fictional business, synthetic data."
    wb.properties.created = wb.properties.modified = BUILD_STAMP
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    _recompress(path)


def _recompress(path: Path) -> None:
    """Re-zip with fixed timestamps so rebuilds are byte-identical (openpyxl stamps the save time)."""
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
