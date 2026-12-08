"""The workbook's sums, done again in plain Python.

This module never looks at the workbook. It works from the job rows and the business rules
alone, so the tests can compare what the Excel formulas compute with an independent answer.
The same numbers go into the Apps Script fixture, so the Google Sheets version is held to them too.

Definitions (the README and the workbook's Start here sheet say the same):
- A job's charge (ex VAT) = fixed fee + hours beyond those included x hourly rate + materials,
  rounded to the cent. Only jobs with status "Done" are charged.
- VAT = charge x 13.5%, rounded to the cent. Total = charge + VAT.
- An invoice is due 14 days after it is sent.
- "As of" is the last day of the report week, or today if that is earlier.
- Payment state as of that day: "Paid", "Not due yet", "Overdue N days", or, for finished work
  with no invoice after 2 days, "Invoice to send".
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta

from .business import (
    ENGINEERS,
    INVOICE_WITHIN_DAYS,
    JOB_TYPES,
    PAYMENT_TERMS_DAYS,
    SERVICES,
    VAT_RATE,
    week_start,
)
from .generate import Job

AGE_BUCKETS = [("Not due yet", 0, 0), ("1 to 30 days", 1, 30), ("31 to 60 days", 31, 60), ("Over 60 days", 61, None)]
TREND_WEEKS = 8


def excel_round(x: float, digits: int = 2) -> float:
    """Round half away from zero, as Excel's ROUND does (Python's round() is banker's rounding)."""
    scale = 10**digits
    shifted = abs(x) * scale
    # A small nudge absorbs binary noise such as 10.115 being stored as 10.11499999...
    rounded = math.floor(shifted + 0.5 + 1e-9)
    return math.copysign(rounded / scale, x)


@dataclass(frozen=True)
class PricedJob:
    job: Job
    week: date
    net: float | None
    vat: float | None
    total: float | None
    due: date | None


def price_job(job: Job) -> PricedJob:
    if job.status != "Done":
        return PricedJob(job, week_start(job.date), None, None, None, None)
    s = SERVICES[job.job_type]
    hours = job.hours or 0.0
    materials = job.materials or 0.0
    net = excel_round(s.fixed_fee + max(0.0, hours - s.hours_included) * s.hourly_rate + materials)
    vat = excel_round(net * VAT_RATE)
    due = job.invoiced + timedelta(days=PAYMENT_TERMS_DAYS) if job.invoiced else None
    return PricedJob(job, week_start(job.date), net, vat, excel_round(net + vat), due)


def as_of(report_week: date, today: date) -> date:
    return min(report_week + timedelta(days=6), today)


def payment_state(p: PricedJob, when: date) -> tuple[int | None, str]:
    """(days overdue, payment flag) for one job as of a given day.

    Days overdue is a number only for an invoice that is sent and unpaid on that day
    (0 when it is not due yet); otherwise None, like the blank cell in the workbook.
    """
    j = p.job
    if j.status != "Done" or j.date > when:
        return None, ""
    if j.invoiced is None or j.invoiced > when:
        return None, ("Invoice to send" if (when - j.date).days > INVOICE_WITHIN_DAYS else "")
    if j.paid is not None and j.paid <= when:
        return None, "Paid"
    days = max(0, (when - p.due).days)
    if days == 0:
        return 0, "Not due yet"
    return days, f"Overdue {days} day{'' if days == 1 else 's'}"


def summarise_week(jobs: list[Job], report_week: date, today: date) -> dict:
    """Every number on the Weekly report sheet, for one week."""
    priced = [price_job(j) for j in jobs]
    when = as_of(report_week, today)
    week_end = report_week + timedelta(days=6)
    done = [p for p in priced if p.week == report_week and p.job.status == "Done"]
    states = [(p, *payment_state(p, when)) for p in priced]
    unpaid = [(p, days) for p, days, _ in states if days is not None]

    def money(values) -> float:
        return round(sum(values), 2)

    by_engineer = []
    for name in ENGINEERS:
        mine = [p for p in done if p.job.engineer == name]
        net = money(p.net for p in mine)
        by_engineer.append(
            {
                "engineer": name,
                "jobs": len(mine),
                "hours": sum(p.job.hours or 0 for p in mine),
                "net": net,
                "average": excel_round(net / len(mine)) if mine else 0.0,
            }
        )
    by_type = []
    for job_type in JOB_TYPES:
        mine = [p for p in done if p.job.job_type == job_type]
        by_type.append({"job_type": job_type, "jobs": len(mine), "net": money(p.net for p in mine)})
    ageing = []
    for label, lo, hi in AGE_BUCKETS:
        mine = [p for p, d in unpaid if d >= lo and (hi is None or d <= hi)]
        ageing.append({"age": label, "invoices": len(mine), "total": money(p.total for p in mine)})
    trend = []
    for k in range(TREND_WEEKS - 1, -1, -1):
        wk = report_week - timedelta(weeks=k)
        mine = [p for p in priced if p.week == wk and p.job.status == "Done"]
        trend.append({"week": wk, "jobs": len(mine), "net": money(p.net for p in mine)})

    return {
        "week": report_week,
        "week_end": week_end,
        "as_of": when,
        "kpis": {
            "jobs_done": len(done),
            "hours": sum(p.job.hours or 0 for p in done),
            "net": money(p.net for p in done),
            "invoiced": money(p.total for p in priced if p.job.invoiced and report_week <= p.job.invoiced <= week_end),
            "paid_in": money(p.total for p in priced if p.job.paid and report_week <= p.job.paid <= week_end),
            "unpaid": money(p.total for p, _ in unpaid),
            "overdue": money(p.total for p, d in unpaid if d > 0),
            "to_invoice": sum(1 for _, _, flag in states if flag == "Invoice to send"),
        },
        "by_engineer": by_engineer,
        "by_type": by_type,
        "ageing": ageing,
        "trend": trend,
        # The invoices behind "Overdue" and "Invoice to send", most overdue first.
        "chase": [
            {"job_no": p.job.job_no, "customer": p.job.customer, "total": p.total, "flag": flag}
            for p, days, flag in sorted(
                (s for s in states if (s[1] or 0) > 0 or s[2] == "Invoice to send"), key=lambda s: -(s[1] or 0)
            )
        ],
    }


def job_rows(jobs: list[Job], report_week: date, today: date) -> list[dict]:
    """The Jobs sheet's worked-out columns for every job, as of the report week."""
    when = as_of(report_week, today)
    rows = []
    for j in jobs:
        p = price_job(j)
        days, flag = payment_state(p, when)
        rows.append(
            {
                "week": p.week,
                "net": p.net,
                "vat": p.vat,
                "total": p.total,
                "due": p.due,
                "days_overdue": days,
                "payment": flag,
            }
        )
    return rows
