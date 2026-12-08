"""The built workbook's structure, reopened with openpyxl: what a client gets when they open it."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest
from openpyxl import load_workbook

from build import FIXTURE, PREVIEW_DATA, WORKBOOK
from tracker.business import JOBS_FIRST_ROW, JOBS_LAST_ROW, PRICE_LIST
from tracker.export import write_fixture, write_preview_data
from tracker.workbook import build_workbook


@pytest.fixture(scope="module")
def wb(workbook_path):
    return load_workbook(workbook_path)


def test_sheets_in_order_and_the_report_opens_first(wb):
    assert wb.sheetnames == ["Start here", "Weekly report", "Jobs", "Price list", "Settings"]
    assert wb.active.title == "Weekly report"


def test_excel_is_asked_to_calculate_on_open(wb):
    assert wb.calculation.fullCalcOnLoad is True


def test_named_ranges_point_at_the_right_cells(wb):
    names = {n: wb.defined_names[n].attr_text for n in wb.defined_names}
    assert names["JobNet"] == f"Jobs!$M${JOBS_FIRST_ROW}:$M${JOBS_LAST_ROW}"
    assert names["JobWeek"] == f"Jobs!$L${JOBS_FIRST_ROW}:$L${JOBS_LAST_ROW}"
    assert names["PriceJobType"] == f"'Price list'!$A$5:$A${4 + len(PRICE_LIST)}"
    assert names["ReportWeek"] == "'Weekly report'!$C$3"
    assert names["AsOf"] == "'Weekly report'!$I$3"
    assert names["VATRate"] == "Settings!$B$4"
    assert len(names) == 33


def test_lookups_use_xlookup_stored_the_way_excel_expects(wb):
    ws = wb["Jobs"]
    net = ws[f"M{JOBS_FIRST_ROW}"].value
    assert net.count("_xlfn.XLOOKUP(") == 3
    assert "PriceJobType" in net and "VATRate" in ws[f"N{JOBS_FIRST_ROW}"].value


def test_formulas_are_filled_down_to_the_last_row(wb):
    ws = wb["Jobs"]
    for col in "LMNOPQR":
        assert ws[f"{col}{JOBS_LAST_ROW}"].value.startswith("=")
        assert f"{JOBS_LAST_ROW}" in ws[f"{col}{JOBS_LAST_ROW}"].value
        assert ws[f"{col}{JOBS_LAST_ROW + 1}"].value is None


def test_typed_columns_hold_values_and_worked_out_columns_hold_formulas(wb, jobs):
    ws = wb["Jobs"]
    for r in range(JOBS_FIRST_ROW, JOBS_FIRST_ROW + len(jobs)):
        assert not any(str(ws.cell(r, c).value).startswith("=") for c in range(1, 12))
        assert all(str(ws.cell(r, c).value).startswith("=") for c in range(12, 19))


def test_report_has_no_typed_numbers(wb):
    """Every number on the report is a formula; the only typed value is the week picked."""
    ws = wb["Weekly report"]
    for row in ws.iter_rows():
        for cell in row:
            if isinstance(cell.value, (int, float)):
                pytest.fail(f"{cell.coordinate} holds a typed number {cell.value}")
    assert ws["C3"].is_date
    formulas = [c.value for row in ws.iter_rows() for c in row if str(c.value).startswith("=")]
    assert sum("SUMIFS(" in f for f in formulas) >= 20
    assert sum("COUNTIFS(" in f for f in formulas) >= 15


def _validations(ws) -> dict[str, tuple[str, str]]:
    return {str(dv.sqref): (dv.type, dv.formula1) for dv in ws.data_validations.dataValidation}


def test_dropdowns_and_checks_on_the_jobs_sheet(wb):
    first, last = JOBS_FIRST_ROW, JOBS_LAST_ROW
    v = _validations(wb["Jobs"])
    assert v[f"D{first}:D{last}"] == ("list", "=ListTowns")
    assert v[f"E{first}:E{last}"] == ("list", "=ListEngineers")
    assert v[f"F{first}:F{last}"] == ("list", "=PriceJobType")
    assert v[f"I{first}:I{last}"] == ("list", "=ListStatus")
    assert v[f"A{first}:A{last}"] == ("custom", f"=COUNTIF(JobNo,A{first})=1")
    assert v[f"G{first}:G{last}"][0] == "decimal"
    assert v[f"B{first}:B{last} J{first}:J{last}"][0] == "date"
    assert v[f"K{first}:K{last}"][1].startswith("=AND(ISNUMBER(")
    assert all(dv.showErrorMessage for dv in wb["Jobs"].data_validations.dataValidation)


def test_week_picker_is_a_dropdown_of_mondays(wb):
    assert _validations(wb["Weekly report"])["C3"] == ("list", "=ListWeeks")
    ws = wb["Settings"]
    assert ws["D11"].value == "=SeasonStart" and ws["D12"].value == "=D11+7"


def test_conditional_formatting_colours_the_flags(wb):
    rules = {
        str(rng.sqref): [r.formula[0] for r in rng.rules if r.formula] for rng in wb["Jobs"].conditional_formatting
    }
    whole = rules[f"A{JOBS_FIRST_ROW}:R{JOBS_LAST_ROW}"]
    assert f'$I{JOBS_FIRST_ROW}="Cancelled"' in whole
    assert f"AND(ISNUMBER($Q{JOBS_FIRST_ROW}),$Q{JOBS_FIRST_ROW}>0)" in whole
    assert f'$R{JOBS_FIRST_ROW}="Invoice to send"' in whole
    report = [r.type for rng in wb["Weekly report"].conditional_formatting for r in rng.rules]
    assert report.count("dataBar") == 2


def test_report_chart_and_print_setup(workbook_path, wb):
    ws = wb["Weekly report"]
    assert ws.page_setup.orientation == "landscape"
    assert ws.sheet_properties.pageSetUpPr.fitToPage
    with zipfile.ZipFile(workbook_path) as z:
        charts = [n for n in z.namelist() if n.startswith("xl/charts/chart")]
        assert len(charts) == 1
        xml = z.read(charts[0]).decode()
        assert "'Weekly report'!$J$18:$J$25" in xml


def test_freeze_panes_and_filter(wb):
    ws = wb["Jobs"]
    assert ws.freeze_panes == f"B{JOBS_FIRST_ROW}"
    assert ws.auto_filter.ref == f"A4:R{JOBS_LAST_ROW}"


def test_fictional_data_notice(wb):
    assert "Fictional business, synthetic data" in wb["Start here"]["B2"].value
    assert "synthetic data" in wb.properties.title


def test_rebuild_is_byte_identical(tmp_path, workbook_path, jobs):
    again = tmp_path / "again.xlsx"
    build_workbook(again, jobs)
    assert again.read_bytes() == workbook_path.read_bytes()


def test_committed_outputs_are_up_to_date(tmp_path, workbook_path, jobs):
    """The workbook, fixture and preview data in git are exactly what build.py produces."""
    assert WORKBOOK.read_bytes() == workbook_path.read_bytes(), "run python build.py"
    write_fixture(tmp_path / "f.json", jobs)
    write_preview_data(tmp_path / "d.js", jobs, workbook_path)
    assert Path(FIXTURE).read_text(encoding="utf-8") == (tmp_path / "f.json").read_text(encoding="utf-8")
    assert Path(PREVIEW_DATA).read_text(encoding="utf-8") == (tmp_path / "d.js").read_text(encoding="utf-8")
