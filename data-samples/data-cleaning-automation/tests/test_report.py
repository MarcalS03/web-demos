"""Report numbers: the week split, and that the headline figures add up."""

from __future__ import annotations

from datetime import date

import pytest

from tidewell.metrics import build_report, weeks_of


def test_weeks_of_merges_short_stubs_into_their_neighbour():
    # November 2026 starts on a Sunday and ends on a Monday.
    assert weeks_of("2026-11") == [
        (date(2026, 11, 1), date(2026, 11, 8)),
        (date(2026, 11, 9), date(2026, 11, 15)),
        (date(2026, 11, 16), date(2026, 11, 22)),
        (date(2026, 11, 23), date(2026, 11, 30)),
    ]
    # September 2026 starts on a Tuesday: the first week is long enough to stand alone.
    assert weeks_of("2026-09")[0] == (date(2026, 9, 1), date(2026, 9, 6))


@pytest.fixture(scope="module")
def report(result):
    return build_report(result, "2026-11")


def test_weeks_add_up_to_the_month(report):
    assert sum(w.jobs for w in report.weeks) == report.jobs
    assert sum(w.revenue for w in report.weeks) == pytest.approx(report.revenue, abs=0.01)


def test_job_types_add_up_to_the_month(report):
    assert report.job_types["jobs"].sum() <= report.jobs  # unclassified jobs are not listed
    assert report.job_types["revenue"].sum() == pytest.approx(report.revenue, abs=0.01)


def test_month_trend_ends_with_the_report_month(report):
    last = report.months.iloc[-1]
    assert (last["month"], last["jobs"], last["revenue"]) == ("2026-11", report.jobs, pytest.approx(report.revenue))


def test_unpaid_ageing_adds_up(report):
    assert report.ageing["invoices"].sum() == len(report.unpaid)
    assert report.ageing["amount"].sum() == pytest.approx(report.unpaid_total, abs=0.01)


def test_report_matches_the_truth(truth, report):
    completed_in_november = sum(j.status == "Completed" and j.day.month == 11 for j in truth.jobs)
    assert report.jobs == completed_in_november
    really_unpaid = [inv for inv in truth.invoices if inv.status == "Unpaid"]
    anonymous = [inv for inv in truth.invoices if inv.number in truth.anonymous_payment_invoices]
    assert len(report.unpaid) == len(really_unpaid) + len(anonymous)


def test_data_quality_shares_are_sensible(report):
    q = report.quality
    assert 0 < q["ready_before"] < q["ready_after"] <= 1
    assert q["issues_to_check"] == q["review_table"]["count"].sum()
