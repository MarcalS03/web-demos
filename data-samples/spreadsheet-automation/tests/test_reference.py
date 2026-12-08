"""The plain-Python reference and the synthetic data: the yardstick the formulas are held to."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from tracker.business import (
    ENGINEERS,
    JOB_TYPES,
    LAST_DAY_WORKED,
    SEASON_START,
    SERVICES,
    STORY_TODAY,
    TOWNS,
    week_start,
)
from tracker.export import season_weeks
from tracker.generate import Job, generate_jobs
from tracker.reference import excel_round, payment_state, price_job, summarise_week


def job(**kw) -> Job:
    base = dict(
        job_no="TW-1",
        date=date(2026, 11, 2),
        customer="A",
        town="Dundalk",
        engineer=ENGINEERS[0],
        job_type="Boiler service",
        hours=1.0,
        materials=0.0,
        status="Done",
        invoiced=date(2026, 11, 3),
        paid=None,
    )
    base.update(kw)
    return Job(**base)


@pytest.mark.parametrize(
    "job_type, hours, total",
    [
        ("Emergency call-out", 0.5, 95.00),
        ("Boiler service", 1.5, 120.00),
        ("Leak & burst pipe repair", 1.0, 85.00),
        ("Radiators & heating controls", 2.0, 180.00),
    ],
)
def test_prices_match_the_trades_site_including_vat(job_type, hours, total):
    assert price_job(job(job_type=job_type, hours=hours)).total == total


def test_extra_hours_and_materials_are_charged():
    p = price_job(job(job_type="Leak & burst pipe repair", hours=1.5, materials=38.40))
    assert (p.net, p.vat, p.total) == (140.79, 19.01, 159.80)


def test_only_finished_work_is_charged():
    for status in ("Booked", "Cancelled"):
        assert price_job(job(status=status)).total is None


def test_excel_round_is_half_away_from_zero():
    assert excel_round(10.115) == 10.12
    assert excel_round(2.675) == 2.68  # stored as 2.67499999..., Excel shows 2.68
    assert excel_round(-1.005) == -1.01
    assert round(2.675, 2) == 2.67  # why Python's round() is not used


@pytest.mark.parametrize(
    "kw, when, expected",
    [
        ({}, date(2026, 11, 10), (0, "Not due yet")),
        ({}, date(2026, 11, 18), (1, "Overdue 1 day")),
        ({}, date(2026, 12, 6), (19, "Overdue 19 days")),
        ({"paid": date(2026, 11, 20)}, date(2026, 12, 6), (None, "Paid")),
        ({"paid": date(2026, 11, 20)}, date(2026, 11, 19), (2, "Overdue 2 days")),
        ({"invoiced": None}, date(2026, 11, 4), (None, "")),
        ({"invoiced": None}, date(2026, 11, 5), (None, "Invoice to send")),
        ({"status": "Cancelled", "invoiced": None}, date(2026, 12, 6), (None, "")),
        ({}, date(2026, 11, 1), (None, "")),
    ],
)
def test_payment_state(kw, when, expected):
    assert payment_state(price_job(job(**kw)), when) == expected


@pytest.mark.parametrize("week", season_weeks(), ids=lambda d: d.isoformat())
def test_report_tables_add_up_to_the_headline_numbers(jobs, week):
    s = summarise_week(jobs, week, STORY_TODAY)
    k = s["kpis"]
    assert sum(e["jobs"] for e in s["by_engineer"]) == k["jobs_done"] == sum(t["jobs"] for t in s["by_type"])
    assert sum(e["net"] for e in s["by_engineer"]) == pytest.approx(k["net"])
    assert sum(t["net"] for t in s["by_type"]) == pytest.approx(k["net"])
    assert sum(a["total"] for a in s["ageing"]) == pytest.approx(k["unpaid"])
    assert k["overdue"] == pytest.approx(sum(a["total"] for a in s["ageing"][1:]))
    assert s["trend"][-1] == {"week": week, "jobs": k["jobs_done"], "net": k["net"]}
    assert sum(1 for c in s["chase"] if c["flag"] == "Invoice to send") == k["to_invoice"]


def test_the_default_week_tells_the_readme_story(jobs):
    s = summarise_week(jobs, date(2026, 11, 30), STORY_TODAY)
    k = s["kpis"]
    assert (k["jobs_done"], k["hours"], k["to_invoice"]) == (22, 54.25, 2)
    assert k["net"] == 7734.58
    assert k["overdue"] == 1415.38
    assert s["as_of"] == date(2026, 12, 6)


# ---------------------------------------------------------------------------
# The synthetic job log
# ---------------------------------------------------------------------------


def test_generator_is_deterministic(jobs):
    assert generate_jobs() == jobs
    assert generate_jobs(seed=1) != jobs


def test_job_log_shape(jobs):
    assert len(jobs) == 307
    assert [j.job_no for j in jobs] == [f"TW-{n:04d}" for n in range(301, 301 + len(jobs))]
    assert jobs[0].date == SEASON_START
    assert all(j.date <= j2.date for j, j2 in zip(jobs, jobs[1:], strict=False))
    assert {j.engineer for j in jobs} == set(ENGINEERS)
    assert {j.job_type for j in jobs} == set(JOB_TYPES)
    assert {j.town for j in jobs} <= set(TOWNS)


def test_statuses_follow_the_calendar(jobs):
    for j in jobs:
        if j.date >= STORY_TODAY:
            assert j.status == "Booked" and j.hours is None
        else:
            assert j.status in ("Done", "Cancelled")
        if j.status != "Done":
            assert (j.hours, j.materials, j.invoiced, j.paid) == (None, None, None, None)
        else:
            assert j.hours > 0 and j.materials >= 0
            assert j.job_type in SERVICES


def test_invoices_and_payments_are_in_order_and_in_the_past(jobs):
    for j in jobs:
        if j.invoiced:
            assert j.date <= j.invoiced <= LAST_DAY_WORKED
        if j.paid:
            assert j.invoiced and j.invoiced <= j.paid <= LAST_DAY_WORKED


def test_two_november_jobs_were_never_invoiced(jobs):
    forgotten = [
        j for j in jobs if j.status == "Done" and j.invoiced is None and j.date < LAST_DAY_WORKED - timedelta(days=2)
    ]
    assert len(forgotten) == 2
    assert all(date(2026, 11, 9) <= j.date <= date(2026, 11, 20) for j in forgotten)


def test_week_start_is_monday():
    assert week_start(date(2026, 12, 6)) == date(2026, 11, 30)
    assert week_start(date(2026, 11, 30)) == date(2026, 11, 30)
    assert SEASON_START.weekday() == 0
