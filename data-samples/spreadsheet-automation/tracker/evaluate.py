"""Recalculate the built workbook without Excel, and compare it with the plain-Python reference.

openpyxl writes formulas but cannot calculate them, and this sample is built where no Excel or
LibreOffice is installed. The `formulas` library (https://pypi.org/project/formulas/) parses the
.xlsx and evaluates its formulas in Python, Excel's rules included (XLOOKUP, SUMIFS, named ranges,
blank cells, text and number comparisons), so the tests can check what Excel will show.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path

import formulas

from .business import ENGINEERS, JOB_TYPES, JOBS_FIRST_ROW
from .generate import Job
from .reference import AGE_BUCKETS, TREND_WEEKS, job_rows, summarise_week

EXCEL_EPOCH = date(1899, 12, 30)
REPORT = "WEEKLY REPORT"
JOBS = "JOBS"
_KEY = re.compile(r"^'\[(?P<book>[^\]]+)\](?P<sheet>[^']+)'!(?P<cell>[A-Z]+\d+)$")


def serial(d: date) -> int:
    """A date as Excel stores it: days since 30 December 1899."""
    return (d - EXCEL_EPOCH).days


def from_serial(n: float) -> date:
    return EXCEL_EPOCH + timedelta(days=int(n))


class Recalculated:
    """The workbook loaded into a formulas model, ready to calculate with different inputs."""

    def __init__(self, path: Path):
        self.book = Path(path).name
        self.model = formulas.ExcelModel().loads(str(path)).finish()

    def key(self, sheet: str, cell: str) -> str:
        return f"'[{self.book}]{sheet.upper()}'!{cell}"

    def calculate(self, inputs: dict[tuple[str, str], object] | None = None) -> dict[tuple[str, str], object]:
        """Every cell's value as {(SHEET, "A1"): value}. Inputs override typed cells first."""
        given = {self.key(s, c): v for (s, c), v in (inputs or {}).items()}
        unknown = [k for k in given if k not in self.model.dsp.data_nodes]
        if unknown:
            # The model only has nodes for cells the file uses; anything else would be ignored.
            raise KeyError(f"Not cells the workbook model knows: {unknown}")
        solution = self.model.calculate(inputs=given) if given else self.model.calculate()
        values = {}
        for k, v in solution.items():
            m = _KEY.match(str(k).upper())
            if m:
                raw = v.value[0][0] if hasattr(v, "value") else v
                values[(m["sheet"], m["cell"])] = _plain(raw)
        return values

    def compare_week(
        self, jobs: list[Job], week: date, today: date | None = None, values: dict | None = None
    ) -> list[str]:
        """Every report cell and every worked-out Jobs cell that differs from the reference."""
        today = today or date.today()
        if values is None:
            values = self.calculate({(REPORT, "C3"): serial(week)})
        expected = expected_cells(jobs, week, today)
        problems = []
        for (sheet, cell), want in expected.items():
            got = values.get((sheet, cell), "")
            if not same(got, want):
                problems.append(f"{sheet}!{cell}: formula gives {got!r}, reference says {want!r}")
        return problems


def _plain(v):
    """numpy scalars to Python numbers; Excel's empty result to ''."""
    if hasattr(v, "item"):
        v = v.item()
    if type(v).__name__ == "XlError":
        return str(v)
    if v is None or (hasattr(formulas, "tokens") and str(v) == "empty"):
        return ""
    return v


def same(got, want, tol: float = 0.005) -> bool:
    if want in (None, ""):
        return got in (None, "")
    if isinstance(want, str):
        return got == want
    return isinstance(got, (int, float)) and not isinstance(got, bool) and abs(got - want) <= tol


def expected_cells(jobs: list[Job], week: date, today: date) -> dict[tuple[str, str], object]:
    """The value each formula cell should show, from the reference calculation."""
    s = summarise_week(jobs, week, today)
    k = s["kpis"]
    cells: dict[tuple[str, str], object] = {
        (REPORT, "F3"): serial(s["week_end"]),
        (REPORT, "I3"): serial(s["as_of"]),
    }
    for col, key in zip(
        "BCDEFHIJ", ["jobs_done", "hours", "net", "invoiced", "paid_in", "unpaid", "overdue", "to_invoice"], strict=True
    ):
        cells[(REPORT, f"{col}6")] = k[key]

    for i, e in enumerate(s["by_engineer"]):
        r = 10 + i
        cells.update({(REPORT, f"C{r}"): e["jobs"], (REPORT, f"D{r}"): e["hours"], (REPORT, f"E{r}"): e["net"]})
        cells[(REPORT, f"F{r}")] = e["net"] / e["jobs"] if e["jobs"] else 0
    r = 10 + len(ENGINEERS)
    cells[(REPORT, f"C{r}")] = k["jobs_done"]
    cells[(REPORT, f"D{r}")] = k["hours"]
    cells[(REPORT, f"E{r}")] = k["net"]
    cells[(REPORT, f"F{r}")] = k["net"] / k["jobs_done"] if k["jobs_done"] else 0

    for i, a in enumerate(s["ageing"]):
        cells[(REPORT, f"I{10 + i}")] = a["invoices"]
        cells[(REPORT, f"J{10 + i}")] = a["total"]
    r = 10 + len(AGE_BUCKETS)
    cells[(REPORT, f"I{r}")] = sum(a["invoices"] for a in s["ageing"])
    cells[(REPORT, f"J{r}")] = k["unpaid"]

    for i, t in enumerate(s["by_type"]):
        cells[(REPORT, f"C{18 + i}")] = t["jobs"]
        cells[(REPORT, f"D{18 + i}")] = t["net"]
    r = 18 + len(JOB_TYPES)
    cells[(REPORT, f"C{r}")] = k["jobs_done"]
    cells[(REPORT, f"D{r}")] = k["net"]

    for i, t in enumerate(s["trend"]):
        r = 18 + i
        cells.update({(REPORT, f"H{r}"): serial(t["week"]), (REPORT, f"I{r}"): t["jobs"], (REPORT, f"J{r}"): t["net"]})
    assert len(s["trend"]) == TREND_WEEKS

    for i, row in enumerate(job_rows(jobs, week, today)):
        r = JOBS_FIRST_ROW + i
        cells[(JOBS, f"L{r}")] = serial(row["week"])
        cells[(JOBS, f"M{r}")] = row["net"]
        cells[(JOBS, f"N{r}")] = row["vat"]
        cells[(JOBS, f"O{r}")] = row["total"]
        cells[(JOBS, f"P{r}")] = serial(row["due"]) if row["due"] else None
        cells[(JOBS, f"Q{r}")] = row["days_overdue"]
        cells[(JOBS, f"R{r}")] = row["payment"]
    return cells
