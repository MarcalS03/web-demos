"""Headless checks on the built workbook: reopen it with openpyxl and compare it with the analysis."""

import sys
import zipfile
from pathlib import Path

import pytest
from openpyxl import load_workbook

from analysis import findings, mess_impact, summarise
from workbook import build_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build import run_checks  # noqa: E402


@pytest.fixture(scope="module")
def built(tmp_path_factory, truth, raw_files, cleaned):
    clean, log = cleaned
    s = summarise(clean)
    impact = mess_impact(raw_files, clean)
    checks = run_checks(truth, clean, log, s)
    path = tmp_path_factory.mktemp("wb") / "dashboard.xlsx"
    build_workbook(path, raw_files, clean, log, s, findings(s, clean, impact), impact, checks)
    return load_workbook(path), s, clean, log, path


def test_sheets_in_order_with_dashboard_active(built):
    wb, *_ = built
    assert wb.sheetnames == ["Read me", "Dashboard", "Summary", "Clean data", "Raw data", "Cleaning log"]
    assert wb.active.title == "Dashboard"


def test_no_formulas_anywhere_on_the_dashboard_or_summary(built):
    wb, *_ = built
    for name in ("Dashboard", "Summary"):
        for row in wb[name].iter_rows():
            assert all(cell.data_type != "f" for cell in row), name


def test_kpi_tiles_show_the_analysis_values(built):
    wb, s, *_ = built
    ws = wb["Dashboard"]
    assert ws["B6"].value == pytest.approx(s.kpis["net_sales"])
    assert ws["E6"].value == s.kpis["orders"]
    assert ws["H6"].value == pytest.approx(s.kpis["aov"])
    assert ws["K6"].value == "August"
    assert ws["N6"].value == "Saturday"


def test_best_month_note_rounds_half_up_like_the_preview_and_readme(built):
    wb, s, *_ = built
    assert s.monthly.loc[8, "net_sales"] == pytest.approx(59950.5)
    assert wb["Dashboard"]["K7"].value.startswith("€59,951,")


def _ref(series):
    return series.val.numRef.f, (series.cat.strRef or series.cat.numRef).f if series.cat else None


def test_dashboard_charts_point_at_summary_ranges(built):
    wb, s, *_ = built
    ws, summary = wb["Dashboard"], wb["Summary"]
    charts = ws._charts
    assert len(charts) == 5
    lengths = []
    for chart in charts:
        series = chart.series[0]
        values, cats = _ref(series)
        assert values.startswith("'Summary'!") and cats.startswith("'Summary'!")
        cells = summary[values.split("!")[1].replace("$", "")]
        lengths.append(len(cells))
        assert all(isinstance(c[0].value, (int, float)) for c in cells)
    assert lengths == [12, len(s.categories), 10, 7, len(s.hourly)]
    # The month chart also carries the month-on-month line on a second axis.
    assert len(charts[0]._charts) == 2


def test_summary_month_values_match(built):
    wb, s, *_ = built
    ws = wb["Summary"]
    months = [ws.cell(r, 3).value for r in range(5, 17)]
    assert months == pytest.approx(list(s.monthly["net_sales"]))
    assert [ws.cell(r, 2).value for r in (5, 16)] == ["January", "December"]


def test_heatmap_cells_match(built):
    wb, s, *_ = built
    ws = wb["Dashboard"]
    hm = s.heatmap
    for i, day in enumerate(hm.index):
        assert ws.cell(45 + i, 2).value == day[:3]
        for j, hour in enumerate(hm.columns):
            assert ws.cell(45 + i, 3 + j).value == pytest.approx(round(float(hm.loc[day, hour]), 1))
    assert len(ws.conditional_formatting) == 1  # one range carrying the colour scale and the white-text rule


def test_clean_and_raw_sheets_hold_every_row(built, raw_files):
    wb, _, clean, log, _ = built
    ws = wb["Clean data"]
    assert ws.max_row == len(clean) + 1
    assert ws.tables["CleanSales"].ref == f"A1:L{len(clean) + 1}"
    raw = wb["Raw data"]
    assert raw.max_row == sum(len(rows) for rows in raw_files.values()) + 1
    flagged = sum(1 for (v,) in raw.iter_rows(min_row=2, min_col=11, max_col=11, values_only=True) if v)
    assert flagged == len(log.row_issues)


def test_cleaning_log_checks_all_passed(built):
    wb, *_ = built
    values = [c for row in wb["Cleaning log"].iter_rows(values_only=True) for c in row if c in ("Passed", "FAILED")]
    assert values and set(values) == {"Passed"}


def test_fictional_data_notice(built):
    wb, *_ = built
    assert "not a real business" in wb["Read me"]["B5"].value
    texts = [c for row in wb["Dashboard"].iter_rows(values_only=True) for c in row if isinstance(c, str)]
    assert any("synthetic" in t for t in texts)


def test_build_is_reproducible(built):
    """No save-time stamps: the same data must give a byte-identical file."""
    wb, *_, path = built
    assert wb.properties.modified == wb.properties.created
    with zipfile.ZipFile(path) as z:
        assert {info.date_time for info in z.infolist()} == {(2026, 1, 1, 0, 0, 0)}
