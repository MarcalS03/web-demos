"""The numbers in the report, worked out from the cleaned tables.

Conventions used throughout:

* Revenue is the invoice's net amount in euro (ex VAT), counted in the month the
  invoice was issued. Void invoices and invoices held for review are left out.
* A job counts in the month it was done, and only when it was completed.
* "Unpaid" is measured on the export date; amounts owed are gross (what the customer pays).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import pandas as pd

from . import config
from .pipeline import Result
from .quality import FIX_LABELS, FIXED, REVIEW, summary_counts


@dataclass
class Week:
    label: str
    start: date
    end: date
    jobs: int
    revenue: float


@dataclass
class Report:
    month: str  # "2026-11"
    month_name: str  # "November 2026"
    previous_name: str
    export_date: date
    jobs: int
    jobs_previous: int
    revenue: float
    revenue_previous: float
    invoices_issued: int
    average_invoice: float
    weeks: list[Week]
    months: pd.DataFrame  # month, label, jobs, revenue
    job_types: pd.DataFrame  # job_type, jobs, revenue (this month)
    customers_served: int
    returning_customers: int
    returning_share: float  # returning customers as a share of customers served this month
    repeat_customers: int  # 2+ completed jobs over the whole period
    customers_total: int
    repeat_revenue_share: float
    top_repeat: pd.DataFrame  # name, jobs, revenue
    unpaid: pd.DataFrame  # one row per unpaid invoice, most overdue first
    unpaid_total: float
    unpaid_unconverted_gbp: float  # unpaid sterling with no readable date, so no euro amount
    unpaid_unconverted_count: int
    ageing: pd.DataFrame  # bucket, invoices, amount
    not_invoiced: pd.DataFrame
    not_invoiced_value: float
    held: pd.DataFrame
    unmatched_payments: pd.DataFrame
    quality: dict = field(default_factory=dict)


DATE_UNKNOWN = "Date unknown"


def _month_key(d: date) -> str:
    return f"{d.year}-{d.month:02d}"


def _month_name(key: str) -> str:
    year, month = map(int, key.split("-"))
    return date(year, month, 1).strftime("%B %Y")


def latest_full_month(result: Result) -> str:
    return _month_key(result.jobs["date"].dropna().max())


def weeks_of(month: str) -> list[tuple[date, date]]:
    """Split a month into Monday-to-Sunday weeks; a stub of under 4 days joins its neighbour."""
    year, mon = map(int, month.split("-"))
    first = date(year, mon, 1)
    last = (date(year + (mon == 12), mon % 12 + 1, 1)) - timedelta(days=1)
    weeks, start = [], first
    while start <= last:
        end = min(start + timedelta(days=6 - start.weekday()), last)
        weeks.append([start, end])
        start = end + timedelta(days=1)
    if len(weeks) > 1 and (weeks[0][1] - weeks[0][0]).days < 3:
        stub = weeks.pop(0)
        weeks[0][0] = stub[0]
    if len(weeks) > 1 and (weeks[-1][1] - weeks[-1][0]).days < 3:
        stub = weeks.pop()
        weeks[-1][1] = stub[1]
    return [(a, b) for a, b in weeks]


def _week_label(a: date, b: date) -> str:
    return f"{a.day}-{b.day} {b:%b}"


def build_report(result: Result, month: str | None = None) -> Report:
    month = month or latest_full_month(result)
    year, mon = map(int, month.split("-"))
    previous = _month_key(date(year, mon, 1) - timedelta(days=1))

    jobs = result.jobs[(result.jobs["status"] == "Completed") & result.jobs["date"].notna()].copy()
    jobs["month"] = jobs["date"].map(_month_key)
    invoices = result.invoices.copy()
    counted = invoices[(invoices["status"] != "Void") & ~invoices["held_for_review"] & invoices["date"].notna()].copy()
    counted["month"] = counted["date"].map(_month_key)
    this_jobs = jobs[jobs["month"] == month]
    this_inv = counted[counted["month"] == month]

    weeks = []
    for a, b in weeks_of(month):
        in_week_jobs = this_jobs[(this_jobs["date"] >= a) & (this_jobs["date"] <= b)]
        in_week_inv = this_inv[(this_inv["date"] >= a) & (this_inv["date"] <= b)]
        weeks.append(Week(_week_label(a, b), a, b, len(in_week_jobs), round(in_week_inv["net_eur"].sum(), 2)))

    month_keys = sorted(set(jobs["month"]) | set(counted["month"]))
    month_keys = [m for m in month_keys if m <= month]
    months = pd.DataFrame(
        {
            "month": month_keys,
            "label": [date(*map(int, m.split("-")), 1).strftime("%b") for m in month_keys],
            "jobs": [int((jobs["month"] == m).sum()) for m in month_keys],
            "revenue": [round(counted.loc[counted["month"] == m, "net_eur"].sum(), 2) for m in month_keys],
        }
    )

    types = pd.DataFrame({"job_type": config.JOB_TYPES})
    types["jobs"] = types["job_type"].map(this_jobs["job_type"].value_counts()).fillna(0).astype(int)
    types["revenue"] = types["job_type"].map(this_inv.groupby("job_type")["net_eur"].sum()).fillna(0).round(2)
    types = types.sort_values(["revenue", "jobs"], ascending=False).reset_index(drop=True)

    # Customers: who came back?
    period_jobs = jobs[jobs["month"] <= month]
    served = set(this_jobs["customer_id"])
    before = set(period_jobs.loc[period_jobs["month"] < month, "customer_id"])
    per_customer = period_jobs.groupby("customer_id").size()
    repeaters = set(per_customer[per_customer >= 2].index)
    period_inv = counted[counted["month"] <= month]
    revenue_by_customer = period_inv.groupby("customer_id")["net_eur"].sum()
    names = result.customers.set_index("customer_id")["name"]
    top_repeat = (
        pd.DataFrame(
            {
                "name": [names[c] for c in repeaters],
                "jobs": [int(per_customer[c]) for c in repeaters],
                "revenue": [round(revenue_by_customer.get(c, 0.0), 2) for c in repeaters],
            }
        )
        .sort_values(["jobs", "revenue"], ascending=False)
        .head(5)
        .reset_index(drop=True)
    )

    # Unpaid invoices on the export date.
    unpaid = invoices[invoices["status"] == "Unpaid"].copy()
    unpaid["customer"] = unpaid["customer_id"].map(names).fillna(unpaid["contact"])
    unpaid["owed_eur"] = unpaid["gross_eur"]
    unpaid["bucket"] = unpaid["days_overdue"].map(_bucket)
    unpaid = unpaid.sort_values(["days_overdue", "owed_eur"], ascending=False).reset_index(drop=True)
    unconverted = unpaid[(unpaid["currency"] == "GBP") & unpaid["date"].isna() & unpaid["gross"].notna()]
    buckets = ["Not yet due", "1-30 days overdue", "31-60 days overdue", "Over 60 days overdue"]
    ageing = pd.DataFrame({"bucket": buckets})
    ageing["invoices"] = ageing["bucket"].map(unpaid["bucket"].value_counts()).fillna(0).astype(int)
    ageing["amount"] = ageing["bucket"].map(unpaid.groupby("bucket")["owed_eur"].sum()).fillna(0).round(2)

    not_invoiced = result.jobs[(result.jobs["status"] == "Completed") & ~result.jobs["invoiced"]].copy()
    held = invoices[invoices["held_for_review"]].copy()
    checks = result.log.to_check()
    unmatched = checks[checks["what"] == "Bank payments that match no invoice"]

    revenue = round(this_inv["net_eur"].sum(), 2)
    period_revenue = revenue_by_customer.sum()
    repeat_revenue = revenue_by_customer.reindex(list(repeaters), fill_value=0.0).sum()
    return Report(
        month=month,
        month_name=_month_name(month),
        previous_name=_month_name(previous),
        export_date=config.EXPORT_DATE,
        jobs=len(this_jobs),
        jobs_previous=int((jobs["month"] == previous).sum()),
        revenue=revenue,
        revenue_previous=round(counted.loc[counted["month"] == previous, "net_eur"].sum(), 2),
        invoices_issued=len(this_inv),
        average_invoice=round(revenue / len(this_inv), 2) if len(this_inv) else 0.0,
        weeks=weeks,
        months=months,
        job_types=types,
        customers_served=len(served),
        returning_customers=len(served & before),
        returning_share=len(served & before) / len(served) if served else 0.0,
        repeat_customers=len(repeaters),
        customers_total=int(per_customer.size),
        repeat_revenue_share=round(repeat_revenue / period_revenue, 4) if period_revenue else 0.0,
        top_repeat=top_repeat,
        unpaid=unpaid,
        unpaid_total=round(unpaid["owed_eur"].sum(), 2),
        unpaid_unconverted_gbp=round(float(unconverted["gross"].sum()), 2),
        unpaid_unconverted_count=len(unconverted),
        ageing=ageing,
        not_invoiced=not_invoiced,
        not_invoiced_value=round(float(not_invoiced["estimated_value_eur"].fillna(0).sum()), 2),
        held=held,
        unmatched_payments=unmatched,
        quality=data_quality(result),
    )


def unconverted_note(report: Report) -> str:
    """The unpaid sterling the euro total leaves out, e.g. "£250.00 on 1 invoice with no readable date"."""
    if not report.unpaid_unconverted_count:
        return ""
    count = report.unpaid_unconverted_count
    return f"£{report.unpaid_unconverted_gbp:,.2f} on {count} invoice{'s' if count != 1 else ''} with no readable date"


def _bucket(days) -> str:
    if days is None or pd.isna(days):
        return DATE_UNKNOWN
    if days <= 0:
        return "Not yet due"
    if days <= 30:
        return "1-30 days overdue"
    if days <= 60:
        return "31-60 days overdue"
    return "Over 60 days overdue"


def data_quality(result: Result) -> dict:
    """Before/after numbers for the data-quality summary.

    "Ready to use" means a row that needed no fix and raised no question: the
    share of such rows in the raw exports is the "before" figure. The "after"
    figure is the share of cleaned records with nothing left to check.
    """
    log = result.log.frame()
    touched = log.dropna(subset=["row"]).groupby(["source", "row"]).size()
    rows_in = sum(result.rows_in.values())
    rows_with_problems = len(touched)
    duplicates = int(((log["status"] == FIXED) & (log["kind"] == "duplicate")).sum())
    junk = int(((log["status"] == FIXED) & (log["kind"] == "junk_row")).sum())

    reviews = log[log["status"] == REVIEW]
    open_records = reviews.groupby(["source", "row"]).ngroups
    records_out = (
        len(result.jobs)
        + int((result.invoices["status"] != "Void").sum())
        + int((result.payments["kind"] == "Customer payment").sum())
    )
    fixed_table, review_table = summary_counts(result.log)
    fixes = int((log["status"] == FIXED).sum()) - duplicates - junk
    return {
        "rows_in": rows_in,
        "rows_in_by_source": dict(result.rows_in),
        "ready_before": round(1 - rows_with_problems / rows_in, 4),
        "records_out": records_out,
        "ready_after": round(1 - open_records / records_out, 4),
        "duplicates_removed": duplicates,
        "junk_rows_removed": junk,
        "values_fixed": fixes,
        "issues_to_check": len(reviews),
        "customer_spellings": int(result.customers["name_variants"].sum()),
        "customers": len(result.customers),
        "fixed_table": fixed_table[~fixed_table["what"].isin([FIX_LABELS["duplicate"], FIX_LABELS["junk_row"]])],
        "review_table": review_table,
    }
