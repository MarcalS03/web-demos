"""Bank payments: match money in to invoices, and decide which invoices are really unpaid."""

from __future__ import annotations

import re
from datetime import timedelta

import pandas as pd

from . import config, rules
from .quality import IssueLog

SOURCE = "Bank statement"


def clean_bank(raw: pd.DataFrame, log: IssueLog) -> pd.DataFrame:
    out = []
    for _, r in raw.iterrows():
        row = int(r["row"])
        money = rules.parse_money(r["amount"])
        rec = {
            "row": row,
            "date": rules.parse_date(r["date"]),
            "details": rules.clean_text(r["details"]),
            "amount": money.amount if money else None,
            "currency": rules.parse_currency(r["currency"]) or "EUR",
        }
        if rec["date"] is None:
            log.review("date_unreadable", SOURCE, row, rec["details"], f'Date "{r["date"]}" could not be read')
        rec["kind"] = "Not a customer payment" if rules.is_non_customer_credit(rec["details"]) else "Customer payment"
        if rec["kind"] != "Customer payment":
            log.fixed(
                "non_customer",
                SOURCE,
                row,
                rec["details"],
                f'"{rec["details"]}" ({rec["amount"]:,.2f}) is not a customer payment, set aside',
            )
        out.append(rec)
    return pd.DataFrame(out)


def _surname_in(details: str, contact: str, names: set[str]) -> bool:
    words = set(re.findall(r"[a-z]+", rules.fold(details).replace("'", "")))
    for name in {contact, *names}:
        key = rules.name_key(name or "").split(" ")
        if key and key[-1] and (key[-1] in words or (len(key) > 1 and key[0] in words and len(key[0]) > 3)):
            return True
    return False


def match_payments(bank: pd.DataFrame, invoices: pd.DataFrame, jobs: pd.DataFrame, log: IssueLog):
    """Match each customer payment to an invoice, then work out each invoice's real status.

    1. The invoice number is in the bank description (most payments).
    2. Otherwise, an open invoice with the same amount and currency, issued up to
       90 days before, for a customer whose surname is in the description.
    Payments that still match nothing are flagged, with a likely invoice when one exists.
    """
    bank = bank.copy()
    invoices = invoices.copy()
    bank["invoice_no"] = None
    bank["match_method"] = None
    live = invoices[invoices["status_given"] != "Void"].set_index("invoice_no")
    names_by_customer = jobs.groupby("customer_id")["customer"].agg(set).to_dict()
    matched: set[str] = set()

    customer_rows = bank[bank["kind"] == "Customer payment"]
    # Pass 1: invoice number quoted.
    for i, p in customer_rows.iterrows():
        number = rules.find_invoice_number(p["details"])
        if number and number in live.index and number not in matched:
            bank.at[i, "invoice_no"], bank.at[i, "match_method"] = number, "Invoice number in description"
            matched.add(number)

    # Pass 2: same amount, recent invoice, surname in the description.
    for i, p in bank[(bank["kind"] == "Customer payment") & bank["invoice_no"].isna()].iterrows():
        open_inv = live[~live.index.isin(matched) & live["date"].notna()]
        if p["date"] is None:
            window = open_inv.iloc[0:0]
        else:
            window = open_inv[
                (open_inv["currency"] == p["currency"])
                & (open_inv["gross"].sub(p["amount"]).abs() < 0.005)
                & (open_inv["date"] <= p["date"])
                & (open_inv["date"] >= p["date"] - timedelta(days=90))
            ]
        named = [
            n
            for n, inv in window.iterrows()
            if _surname_in(p["details"], inv["contact"], names_by_customer.get(inv["customer_id"], set()))
        ]
        if len(named) == 1:
            bank.at[i, "invoice_no"], bank.at[i, "match_method"] = named[0], "Amount and name"
            matched.add(named[0])
        else:
            hint = ""
            if len(window) >= 1:
                hint = " Possibly " + ", ".join(window.index[:3]) + " (same amount, still unpaid)."
            log.review(
                "unmatched_payment",
                SOURCE,
                p["row"],
                p["details"],
                f'{p["currency"]} {p["amount"]:,.2f} on {rules.day_text(p["date"])} ("{p["details"]}") '
                f"matches no invoice.{hint}",
            )

    # Each invoice's status: paid when the bank shows the money, or the accounts say so.
    paid = bank.dropna(subset=["invoice_no"]).set_index("invoice_no")
    status, paid_on, paid_amount = [], [], []
    for idx, inv in invoices.iterrows():
        number = inv["invoice_no"]
        if inv["status_given"] == "Void":
            status.append("Void")
            paid_on.append(None)
            paid_amount.append(None)
            continue
        if number in paid.index:
            p = paid.loc[number]
            status.append("Paid")
            paid_on.append(p["date"])
            paid_amount.append(p["amount"])
            if inv["status_given"] != "Paid":
                log.fixed(
                    "paid_status",
                    "Accounting export",
                    inv["row"],
                    number,
                    f"Shown as unpaid, but the bank received {p['currency']} {p['amount']:,.2f} "
                    f"on {rules.day_text(p['date'])}",
                )
            difference = round(p["amount"] - inv["gross"], 2)
            if difference and abs(difference) <= 0.02 and inv["gross_was_rebuilt"]:
                # A total worked out from the net amount can be a cent out from rounding;
                # the bank shows what the customer was actually asked for.
                invoices.at[idx, "gross"] = p["amount"]
                invoices.at[idx, "vat"] = round(p["amount"] - inv["net"], 2)
                invoices.at[idx, "gross_eur"] = rules.to_eur(p["amount"], inv["currency"], inv["date"])
                log.fixed(
                    "amount_missing",
                    "Accounting export",
                    inv["row"],
                    number,
                    f"Total worked out from the net was {inv['gross']:,.2f}; set to the {p['amount']:,.2f} paid "
                    "(a one-cent rounding difference)",
                )
            elif difference:
                log.review(
                    "payment_mismatch",
                    "Accounting export",
                    inv["row"],
                    number,
                    f"Invoice total {inv['currency']} {inv['gross']:,.2f}, but {p['currency']} {p['amount']:,.2f} "
                    f"was paid on {rules.day_text(p['date'])}",
                )
        elif inv["status_given"] == "Paid":
            status.append("Paid")
            paid_on.append(inv["paid_on_given"])
            paid_amount.append(inv["gross"])
        else:
            status.append("Unpaid")
            paid_on.append(None)
            paid_amount.append(None)
    invoices["status"] = status
    invoices["paid_on"] = paid_on
    invoices["paid_amount"] = paid_amount
    due = invoices["date"].map(lambda d: d + timedelta(days=config.PAYMENT_TERMS_DAYS) if d else None)
    invoices["due_date"] = due
    invoices["days_overdue"] = [
        max((config.EXPORT_DATE - d).days, 0) if s == "Unpaid" and d else None for s, d in zip(status, due, strict=True)
    ]
    return bank, invoices
