"""Step 1: read each export and map its columns onto one shared layout.

Nothing is cleaned here. Values are kept exactly as exported, so the cleaning
step can compare before and after and log every change. Rows that are not
data at all (title rows, month separators, blank rows) are dropped and logged.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

from . import config
from .quality import IssueLog
from .rules import clean_text, is_blank, parse_date

SOURCE_LABELS = {
    "office_sheet": "Office spreadsheet",
    "booking_app": "Booking app",
    "invoices": "Accounting export",
    "bank": "Bank statement",
}

# Shared layout for jobs, and how each tool names those columns.
JOB_COLUMNS = [
    "source",
    "row",
    "job_id",
    "date",
    "customer",
    "street",
    "town",
    "eircode",
    "job_text",
    "engineer",
    "status_text",
    "notes",
]
SHEET_COLUMNS = {
    "Date": "date",
    "Customer": "customer",
    "Address": "street",
    "Town": "town",
    "Eircode": "eircode",
    "Job": "job_text",
    "Engineer": "engineer",
    "Notes": "notes",
}
APP_COLUMNS = {
    "job_id": "job_id",
    "scheduled_start": "date",
    "customer_full_name": "customer",
    "address_line_1": "street",
    "town": "town",
    "eircode": "eircode",
    "service_type": "job_text",
    "technician": "engineer",
    "status": "status_text",
    "notes": "notes",
}
INVOICE_COLUMNS = {
    "Invoice #": "invoice_no",
    "Date": "date",
    "Contact": "contact",
    "Reference": "reference",
    "Description": "description",
    "Net": "net",
    "VAT rate": "vat_rate",
    "VAT": "vat",
    "Total": "total",
    "Currency": "currency",
    "Status": "status",
    "Paid on": "paid_on",
}
BANK_COLUMNS = {"Date": "date", "Details": "details", "Amount": "amount", "Currency": "currency"}


def load_office_sheet(path: Path, log: IssueLog) -> pd.DataFrame:
    """The shared Excel sheet. Its header is not on the first row, and it has separator rows."""
    source = SOURCE_LABELS["office_sheet"]
    ws = load_workbook(path, read_only=True, data_only=True).worksheets[0]
    rows = list(ws.iter_rows(values_only=True))

    header_index = next(i for i, row in enumerate(rows) if {"Date", "Customer"} <= {clean_text(v) for v in row})
    for i in range(header_index):
        log.fixed("junk_row", source, i + 1, "", f'Title row above the header removed: "{clean_text(rows[i][0])}"')
    header = [clean_text(v) for v in rows[header_index]]

    records = []
    for i, values in enumerate(rows[header_index + 1 :], start=header_index + 2):
        values = list(values) + [None] * (len(header) - len(values))
        filled = [v for v in values if not is_blank(v)]
        if not filled:
            log.fixed("junk_row", source, i, "", "Blank row removed")
            continue
        first = values[0]
        if len(filled) == 1 and not isinstance(first, datetime) and parse_date(first) is None:
            log.fixed("junk_row", source, i, "", f'Month separator row removed: "{clean_text(first)}"')
            continue
        record = {SHEET_COLUMNS[h]: v for h, v in zip(header, values, strict=False) if h in SHEET_COLUMNS}
        record.update(source=source, row=i, job_id=None, status_text=None)
        records.append(record)
    return pd.DataFrame(records, columns=JOB_COLUMNS)


def _read_csv(path: Path, columns: dict[str, str], source: str) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")
    missing = set(columns) - set(df.columns)
    if missing:
        raise ValueError(f"{path.name} is missing expected columns: {sorted(missing)}")
    df = df.rename(columns=columns)[list(columns.values())]
    df.insert(0, "row", range(2, len(df) + 2))  # header is row 1
    df.insert(0, "source", source)
    return df


def load_booking_app(path: Path) -> pd.DataFrame:
    df = _read_csv(path, APP_COLUMNS, SOURCE_LABELS["booking_app"])
    return df[JOB_COLUMNS]


def load_invoices(path: Path) -> pd.DataFrame:
    return _read_csv(path, INVOICE_COLUMNS, SOURCE_LABELS["invoices"])


def load_bank(path: Path) -> pd.DataFrame:
    return _read_csv(path, BANK_COLUMNS, SOURCE_LABELS["bank"])


def load_all(raw_dir: Path, log: IssueLog) -> dict[str, pd.DataFrame]:
    files = {key: raw_dir / name for key, name in config.RAW_FILES.items()}
    for key, path in files.items():
        if not path.exists():
            raise FileNotFoundError(f"Missing export for {SOURCE_LABELS[key]}: {path}")
    return {
        "office_sheet": load_office_sheet(files["office_sheet"], log),
        "booking_app": load_booking_app(files["booking_app"]),
        "invoices": load_invoices(files["invoices"]),
        "bank": load_bank(files["bank"]),
    }
