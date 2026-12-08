"""The issue log: one line for every value the pipeline fixed and every problem it could not fix.

The log is what makes the clean-up visible. It becomes the "Issues to check"
sheet for the office, and the counts behind the before/after summary.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd

FIXED = "Fixed"
REVIEW = "Check"

# Plain-English names for each kind of fix, in the order the summary shows them.
FIX_LABELS = {
    "junk_row": "Title, separator and blank rows removed",
    "duplicate": "Duplicate rows removed",
    "date": "Dates written in a non-standard way",
    "name": 'Names tidied (capitals, titles, "Surname, First")',
    "customer_merge": "Misspelt names merged into the right customer",
    "address": 'Addresses tidied ("Rd" to "Road" and similar)',
    "town": "Towns standardised or filled in",
    "eircode": "Eircodes formatted",
    "job_type": "Job descriptions mapped to a service",
    "status": "Cancellations read from notes",
    "amount_text": 'Amounts typed as text ("€1,234.50", "405,00")',
    "amount_missing": "Missing net, VAT or total worked out",
    "vat": "VAT amounts that did not add up, recalculated",
    "currency": "Currencies filled in or sterling converted to euro",
    "invoice_link": "Invoices linked to their job without a job number",
    "void": "Voided invoices left out of the totals",
    "paid_status": "Invoices marked paid from the bank statement",
    "non_customer": "Bank credits that are not customer payments set aside",
}
REVIEW_LABELS = {
    "not_invoiced": "Finished jobs with no invoice",
    "amount_outlier": "Invoice amounts that look wrong",
    "payment_mismatch": "Payments that do not match the invoice amount",
    "unmatched_payment": "Bank payments that match no invoice",
    "unknown_job_type": "Jobs whose type could not be worked out",
    "unlinked_invoice": "Invoices that match no job",
    "date_unreadable": "Dates that could not be read",
    "gbp_undated": "Sterling invoices with no readable date: not in the euro total",
    "town_unknown": "Addresses with no town or Eircode",
}


@dataclass
class Issue:
    status: str  # FIXED or REVIEW
    kind: str  # a key of FIX_LABELS or REVIEW_LABELS
    source: str  # which export the row came from
    row: int | None  # row number as seen in Excel or a text editor (header = row 1)
    record: str  # job, invoice or payment identifier
    detail: str  # what was wrong and what was done, in plain English


class IssueLog:
    def __init__(self) -> None:
        self.issues: list[Issue] = []

    def fixed(self, kind: str, source: str, row: int | None, record: str, detail: str) -> None:
        assert kind in FIX_LABELS, kind
        self.issues.append(Issue(FIXED, kind, source, row, record, detail))

    def review(self, kind: str, source: str, row: int | None, record: str, detail: str) -> None:
        assert kind in REVIEW_LABELS, kind
        self.issues.append(Issue(REVIEW, kind, source, row, record, detail))

    def frame(self) -> pd.DataFrame:
        columns = ["status", "kind", "source", "row", "record", "detail"]
        df = pd.DataFrame([asdict(i) for i in self.issues], columns=columns)
        df["row"] = df["row"].astype("Int64")
        return df

    def to_check(self) -> pd.DataFrame:
        df = self.frame()
        df = df[df["status"] == REVIEW].copy()
        df["what"] = df["kind"].map(REVIEW_LABELS)
        order = {kind: i for i, kind in enumerate(REVIEW_LABELS)}
        df = df.sort_values(["kind", "source", "row"], key=lambda s: s.map(order) if s.name == "kind" else s)
        return df[["what", "source", "row", "record", "detail"]].reset_index(drop=True)


def summary_counts(log: IssueLog) -> tuple[pd.DataFrame, pd.DataFrame]:
    """How many values were fixed and how many problems need checking, by kind."""
    df = log.frame()
    fixed = df[df["status"] == FIXED]["kind"].value_counts()
    review = df[df["status"] == REVIEW]["kind"].value_counts()
    fixed_table = pd.DataFrame(
        [(label, int(fixed.get(kind, 0))) for kind, label in FIX_LABELS.items() if fixed.get(kind, 0)],
        columns=["what", "count"],
    )
    review_table = pd.DataFrame(
        [(label, int(review.get(kind, 0))) for kind, label in REVIEW_LABELS.items() if review.get(kind, 0)],
        columns=["what", "count"],
    )
    return fixed_table, review_table
