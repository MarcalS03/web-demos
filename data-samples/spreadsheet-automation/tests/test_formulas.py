"""The workbook's formulas, recalculated without Excel, against the plain-Python reference.

Every check compares every formula cell on the Weekly report and every worked-out cell on the
Jobs sheet (307 rows x 7 columns), not a sample of them.
"""

from __future__ import annotations

from datetime import date

import pytest
from openpyxl import load_workbook

from tracker.business import DEFAULT_REPORT_WEEK, JOBS_FIRST_ROW
from tracker.evaluate import JOBS, REPORT, Recalculated, expected_cells, serial
from tracker.generate import Job
from tracker.reference import price_job, summarise_week


def test_default_week_matches_the_reference_in_every_cell(recalculated, default_values, jobs):
    assert default_values[(REPORT, "C3")] == serial(DEFAULT_REPORT_WEEK)
    assert recalculated.compare_week(jobs, DEFAULT_REPORT_WEEK, values=default_values) == []


def test_the_comparison_would_catch_a_wrong_number(recalculated, default_values, jobs):
    """Negative control: a different job log must not pass as the same."""
    changed = list(jobs)
    j = next(
        x
        for x in changed
        if x.status == "Done" and x.date >= DEFAULT_REPORT_WEEK and x.job_type == "Leak & burst pipe repair"
    )
    i = changed.index(j)
    changed[i] = Job(
        j.job_no,
        j.date,
        j.customer,
        j.town,
        j.engineer,
        j.job_type,
        j.hours + 2,
        j.materials,
        j.status,
        j.invoiced,
        j.paid,
    )
    problems = recalculated.compare_week(changed, DEFAULT_REPORT_WEEK, values=default_values)
    assert any(p.startswith("WEEKLY REPORT!C6:") for p in problems)  # hours on site
    assert any(p.startswith(f"JOBS!M{JOBS_FIRST_ROW + i}:") for p in problems)  # that job's charge


@pytest.mark.parametrize("week", [date(2026, 9, 7), date(2026, 10, 19)], ids=["first-week", "mid-october"])
def test_picking_another_week_recalculates_everything(recalculated, jobs, week):
    """The first week has no history for the 8-week trend; mid-October crosses the clock change."""
    assert recalculated.compare_week(jobs, week) == []


def test_current_week_is_as_of_today(recalculated, jobs):
    """For a week not over yet, the figures are as of TODAY(): the week ahead is only bookings."""
    week = date(2026, 12, 7)
    values = recalculated.calculate({(REPORT, "C3"): serial(week)})
    today = date.today()
    assert values[(REPORT, "I3")] == serial(min(date(2026, 12, 13), today))
    assert recalculated.compare_week(jobs, week, today=today, values=values) == []


def test_changing_a_price_reprices_every_job_and_the_report(recalculated, default_values, jobs):
    """'Price list'!B6 is the boiler service fee: raise it by €10 and see it flow through."""
    values = recalculated.calculate({("PRICE LIST", "B6"): 115.73})
    week_services = [
        j
        for j in jobs
        if j.status == "Done" and j.job_type == "Boiler service" and price_job(j).week == DEFAULT_REPORT_WEEK
    ]
    assert week_services, "the default week has boiler services"
    for i, j in enumerate(jobs):
        if j.job_type == "Boiler service" and j.status == "Done":
            r = JOBS_FIRST_ROW + i
            assert values[(JOBS, f"M{r}")] == pytest.approx(default_values[(JOBS, f"M{r}")] + 10)
    assert values[(REPORT, "D6")] == pytest.approx(default_values[(REPORT, "D6")] + 10 * len(week_services))


def test_a_newly_typed_job_shows_up_everywhere(tmp_path, workbook_path, jobs):
    """Type a job into the next empty row, as the office would, and recalculate the saved file."""
    new = Job(
        "TW-0700",
        date(2026, 12, 2),
        "Una Lennon",
        "Ardee",
        "Aoife McCann",
        "Leak & burst pipe repair",
        2.0,
        21.5,
        "Done",
        None,
        None,
    )
    wb = load_workbook(workbook_path)
    ws = wb["Jobs"]
    r = JOBS_FIRST_ROW + len(jobs)
    assert ws[f"A{r}"].value is None and str(ws[f"M{r}"].value).startswith("=")
    for col, v in zip(
        "ABCDEFGHI",
        [
            new.job_no,
            new.date,
            new.customer,
            new.town,
            new.engineer,
            new.job_type,
            new.hours,
            new.materials,
            new.status,
        ],
        strict=True,
    ):
        ws[f"{col}{r}"] = v
    edited = tmp_path / "typed.xlsx"
    wb.save(edited)

    book = Recalculated(edited)
    values = book.calculate()
    assert values[(JOBS, f"M{r}")] == pytest.approx(74.89 + 1.0 * 55 + 21.5)
    assert values[(JOBS, f"R{r}")] == "Invoice to send"
    assert book.compare_week(jobs + [new], DEFAULT_REPORT_WEEK, values=values) == []
    before = summarise_week(jobs, DEFAULT_REPORT_WEEK, date(2026, 12, 7))["kpis"]
    assert values[(REPORT, "B6")] == before["jobs_done"] + 1
    assert values[(REPORT, "J6")] == before["to_invoice"] + 1


def test_every_formula_cell_is_checked(default_values, jobs):
    """The comparison covers the whole report and every job row, so nothing is left unchecked."""
    cells = expected_cells(jobs, DEFAULT_REPORT_WEEK, date.today())
    report_formulas = {k for k in default_values if k[0] == REPORT}
    checked = {k for k in cells if k[0] == REPORT}
    # Everything on the report that is not text (titles, labels, names) or the week input is compared.
    text = {k for k in report_formulas if isinstance(default_values[k], str)}
    assert report_formulas - checked - text - {(REPORT, "C3")} == set()
    assert len([k for k in cells if k[0] == JOBS]) == 7 * len(jobs)
