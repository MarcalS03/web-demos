"""Runs the whole clean-up: load, clean, de-duplicate, match, link, then write the outputs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from . import config
from . import invoices as inv
from . import jobs as jb
from . import payments as pay
from .load import SOURCE_LABELS, load_all
from .quality import FIXED, IssueLog


@dataclass
class Result:
    jobs: pd.DataFrame
    invoices: pd.DataFrame
    payments: pd.DataFrame
    customers: pd.DataFrame
    log: IssueLog
    rows_in: dict[str, int]  # rows below the header in each export, junk rows included


def run(raw_dir: Path = config.RAW_DIR) -> Result:
    log = IssueLog()
    raw = load_all(raw_dir, log)
    junk = log.frame()
    rows_in = {
        SOURCE_LABELS["office_sheet"]: len(raw["office_sheet"]) + int((junk["source"] == "Office spreadsheet").sum()),
        SOURCE_LABELS["booking_app"]: len(raw["booking_app"]),
        SOURCE_LABELS["invoices"]: len(raw["invoices"]),
        SOURCE_LABELS["bank"]: len(raw["bank"]),
    }

    jobs_raw = pd.concat([raw["office_sheet"], raw["booking_app"]], ignore_index=True)
    jobs, customers = jb.build_jobs(jobs_raw, log)

    invoices = inv.clean_invoices(raw["invoices"], log)
    invoices = inv.link_invoices(invoices, jobs, log)
    invoices = inv.attach_customers_to_unlinked(invoices, customers, log)
    jobs = inv.fill_job_types_from_invoices(jobs, invoices, log)
    invoices = inv.flag_amount_outliers(invoices, jobs, log)
    jobs = inv.flag_not_invoiced(jobs, invoices, log)

    bank = pay.clean_bank(raw["bank"], log)
    bank, invoices = pay.match_payments(bank, invoices, jobs, log)

    return Result(jobs, invoices, bank, customers, log, rows_in)


# ----------------------------------------------------------------------------
# Tidy outputs
# ----------------------------------------------------------------------------

JOB_OUTPUT = [
    "job_ref",
    "date",
    "customer_id",
    "customer",
    "street",
    "town",
    "eircode",
    "job_type",
    "status",
    "engineer",
    "invoiced",
    "source",
    "row",
]
INVOICE_OUTPUT = [
    "invoice_no",
    "date",
    "job_ref",
    "customer_id",
    "contact",
    "description",
    "job_type",
    "currency",
    "net",
    "vat",
    "gross",
    "net_eur",
    "gross_eur",
    "status",
    "paid_on",
    "due_date",
    "days_overdue",
    "held_for_review",
    "link_method",
    "row",
]
PAYMENT_OUTPUT = ["date", "details", "amount", "currency", "kind", "invoice_no", "match_method", "row"]


def tidy_tables(result: Result) -> dict[str, pd.DataFrame]:
    customers = result.customers.drop(columns="name_variants")
    jobs = result.jobs[JOB_OUTPUT].rename(columns={"source": "source_file", "row": "source_row"})
    # One row per job with its invoice and payment: the table most analyses start from.
    live = result.invoices[result.invoices["status"] != "Void"]
    job_invoice = jobs.merge(
        live[["job_ref", "invoice_no", "date", "net_eur", "gross_eur", "status", "paid_on", "days_overdue"]].rename(
            columns={"date": "invoice_date", "status": "invoice_status"}
        ),
        on="job_ref",
        how="left",
    )
    return {
        "jobs": jobs,
        "invoices": result.invoices[INVOICE_OUTPUT].rename(columns={"row": "source_row"}),
        "payments": result.payments[PAYMENT_OUTPUT].rename(columns={"row": "source_row"}),
        "customers": customers,
        "jobs_with_invoices": job_invoice,
        "issues_log": result.log.frame(),
    }


def write_outputs(result: Result, out_dir: Path = config.CLEAN_DIR) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, df in tidy_tables(result).items():
        path = out_dir / f"{name}.csv"
        df.to_csv(path, index=False, float_format="%.2f", lineterminator="\n")
        paths.append(path)
    return paths


def fixed_count(result: Result) -> int:
    df = result.log.frame()
    return int((df["status"] == FIXED).sum())
