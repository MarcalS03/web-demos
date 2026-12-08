"""Invoices: clean the accounting export, then link every invoice to the job it bills."""

from __future__ import annotations

import re
from datetime import date, timedelta

import pandas as pd

from . import config, rules
from .customers import business_key, names_compatible, similarity
from .quality import IssueLog

SOURCE = "Accounting export"


def _plain_number(text: str) -> bool:
    return bool(re.fullmatch(r"-?\d+(\.\d{1,2})?", text))


def clean_invoices(raw: pd.DataFrame, log: IssueLog) -> pd.DataFrame:
    # Exact duplicates first: the same invoice exported twice.
    value_cols = [c for c in raw.columns if c not in ("source", "row")]
    dup = raw.duplicated(subset=value_cols, keep="first")
    first_row = raw[~dup].set_index("invoice_no")["row"]
    for _, r in raw[dup].iterrows():
        log.fixed(
            "duplicate",
            SOURCE,
            r["row"],
            r["invoice_no"],
            f"Same invoice as row {first_row.get(r['invoice_no'], '?')}, exported twice",
        )
    raw = raw[~dup]

    out = []
    for _, r in raw.iterrows():
        row = int(r["row"])
        number = rules.clean_invoice_number(r["invoice_no"]) or rules.clean_text(r["invoice_no"])
        rec = {"invoice_no": number, "row": row}

        day = rules.parse_date(r["date"])
        text = rules.clean_text(r["date"])
        if day is None:
            log.review("date_unreadable", SOURCE, row, number, f'Date "{text}" could not be read')
        elif not re.fullmatch(r"\d{2}/\d{2}/\d{4}", text):
            log.fixed("date", SOURCE, row, number, f'Date "{text}" read as {day:%d/%m/%Y}')
        rec["date"] = day

        contact = rules.clean_person_name(r["contact"])
        if r["contact"] and contact != r["contact"]:
            log.fixed("name", SOURCE, row, number, f'Contact "{r["contact"]}" tidied to "{contact}"')
        rec["contact"] = contact
        rec["reference"] = rules.clean_text(r["reference"])
        rec["job_ref_given"] = rules.clean_job_reference(r["reference"])
        rec["description"] = rules.clean_text(r["description"])

        # Money: read the three amounts and the rate, whatever their format.
        parsed = {k: rules.parse_money(r[k]) for k in ("net", "vat", "total")}
        odd = [rules.clean_text(r[k]) for k in ("net", "vat", "total") if r[k] and not _plain_number(r[k].strip())]
        if odd:
            log.fixed("amount_text", SOURCE, row, number, "Amounts read from text: " + ", ".join(f'"{v}"' for v in odd))
        rate = rules.parse_vat_rate(r["vat_rate"])
        if r["vat_rate"] and r["vat_rate"].strip() != "13.5%":
            log.fixed("amount_text", SOURCE, row, number, f'VAT rate "{r["vat_rate"]}" read as {rate:.1%}')

        currency = rules.parse_currency(r["currency"])
        hinted = {m.currency for m in parsed.values() if m and m.currency}
        if currency is None:
            currency = hinted.pop() if len(hinted) == 1 else "EUR"
            why = "from the £ sign" if currency == "GBP" else "no £ sign, so euro"
            log.fixed("currency", SOURCE, row, number, f"Blank currency set to {currency} ({why})")
        elif rules.clean_text(r["currency"]) != currency:
            log.fixed("currency", SOURCE, row, number, f'Currency "{r["currency"]}" written as {currency}')
        rec["currency"] = currency

        amounts = rules.reconcile_amounts(
            *(parsed[k].amount if parsed[k] else None for k in ("net", "vat", "total")), rate
        )
        if amounts is None:
            log.review("amount_outlier", SOURCE, row, number, "No amount on the invoice at all")
            rec.update(net=None, vat=None, gross=None, gross_was_rebuilt=False)
        else:
            if amounts.rebuilt:
                missing = [k for k in ("net", "vat", "total") if parsed[k] is None]
                log.fixed(
                    "amount_missing",
                    SOURCE,
                    row,
                    number,
                    f"Blank {', '.join(missing)} worked out at 13.5% VAT (total {currency} {amounts.gross:,.2f})",
                )
            if amounts.vat_corrected:
                log.fixed(
                    "vat",
                    SOURCE,
                    row,
                    number,
                    f"VAT {parsed['vat'].amount:,.2f} did not add up to the total, recalculated as {amounts.vat:,.2f}",
                )
            rec.update(
                net=amounts.net,
                vat=amounts.vat,
                gross=amounts.gross,
                gross_was_rebuilt=amounts.rebuilt and parsed["total"] is None,
            )

        if currency == "GBP" and day and amounts:
            rate_fx = config.EUR_PER_GBP[f"{day.year}-{day.month:02d}"]
            rec["net_eur"] = rules.to_eur(amounts.net, "GBP", day)
            rec["gross_eur"] = rules.to_eur(amounts.gross, "GBP", day)
            log.fixed(
                "currency",
                SOURCE,
                row,
                number,
                f"£{amounts.gross:,.2f} converted to €{rec['gross_eur']:,.2f} at {rate_fx} (Newry job)",
            )
        else:
            if currency == "GBP" and amounts:
                log.review(
                    "gbp_undated",
                    SOURCE,
                    row,
                    number,
                    f"£{amounts.gross:,.2f} cannot be converted to euro without a date, not in euro totals",
                )
            rec["net_eur"] = amounts.net if amounts and currency == "EUR" else None
            rec["gross_eur"] = amounts.gross if amounts and currency == "EUR" else None

        rec["status_given"] = rules.invoice_status(r["status"])
        if rec["status_given"] == "Void":
            log.fixed("void", SOURCE, row, number, "Voided invoice left out of revenue and unpaid totals")
        rec["paid_on_given"] = rules.parse_date(r["paid_on"])
        out.append(rec)
    return pd.DataFrame(out)


# ----------------------------------------------------------------------------
# Linking invoices to jobs
# ----------------------------------------------------------------------------

_DATE_HINT = re.compile(r"\b(\d{1,2})/(\d{1,2})\b")


def _contact_matches(contact: str, customer_names: set[str]) -> bool:
    if not contact:
        return True  # blank contact: decided on the other evidence
    for name in customer_names:
        if names_compatible(contact, name) or (business_key(contact) and business_key(contact) == business_key(name)):
            return True
    return False


def _name_has_word(names: set[str], word: str) -> bool:
    """Whether any spelling of the customer's name contains this word, allowing a typo."""
    return any(similarity(word, part) >= 0.8 for n in names for part in rules.name_key(n).split(" "))


def _reference_hints(reference: str, year: int) -> tuple[date | None, str | None]:
    """A free-text reference like "Murphy - 02/06" or "job 3/6" can name the day and the customer."""
    day = None
    m = _DATE_HINT.search(reference)
    if m:
        try:
            day = date(year, int(m[2]), int(m[1]))
        except ValueError:
            day = None
    word = reference.split(" ")[0] if reference and not reference.lower().startswith("job") else None
    return day, (rules.name_key(word) if word else None)


def link_invoices(invoices: pd.DataFrame, jobs: pd.DataFrame, log: IssueLog) -> pd.DataFrame:
    """Give each invoice the job it bills: by booking-app ID when given, else by matching.

    Matching looks for a completed, not-yet-invoiced job up to 7 days before the
    invoice date, for a customer whose name fits the invoice contact, and whose
    job type fits the invoice description. A date or name in a free-text
    reference narrows it down further. Ambiguous cases are left unlinked and flagged.
    """
    invoices = invoices.copy()
    invoices["job_ref"] = None
    invoices["link_method"] = None
    names_by_customer = jobs.groupby("customer_id")["customer"].agg(set).to_dict()
    completed = jobs[(jobs["status"] == "Completed") & jobs["date"].notna()]
    by_app_id = jobs.set_index("job_id")["job_ref"].dropna().to_dict()
    taken: set[str] = set()

    live = invoices["status_given"] != "Void"
    # Pass 1: invoices that quote the booking-app job ID.
    for i, inv in invoices[live & invoices["job_ref_given"].notna()].iterrows():
        ref = by_app_id.get(inv["job_ref_given"])
        if ref and ref not in taken:
            invoices.at[i, "job_ref"], invoices.at[i, "link_method"] = ref, "Job ID on invoice"
            taken.add(ref)

    # Pass 2: everything else, matched on date, customer name and job type.
    for i, inv in invoices[live & invoices["job_ref"].isna()].iterrows():
        if inv["date"] is None:
            continue
        hint_day, hint_word = _reference_hints(inv["reference"], inv["date"].year)
        inv_type = rules.classify_job_type(inv["description"])
        window = completed[
            (completed["date"] <= inv["date"])
            & (completed["date"] >= inv["date"] - timedelta(days=7))
            & (~completed["job_ref"].isin(taken))
        ]
        candidates = []
        for _, job in window.iterrows():
            names = names_by_customer[job["customer_id"]]
            if not _contact_matches(inv["contact"], names):
                continue
            if inv_type and job["job_type"] and inv_type != job["job_type"]:
                continue
            if hint_day and hint_day != job["date"]:
                continue
            if hint_word and not _name_has_word(names, hint_word):
                continue
            candidates.append(job)
        if not inv["contact"] and len(candidates) > 1:
            candidates = []  # nothing but the date and the description to go on: too risky
        if len(candidates) == 1 or (len(candidates) > 1 and len({c["customer_id"] for c in candidates}) == 1):
            job = min(candidates, key=lambda c: (inv["date"] - c["date"]).days)
            invoices.at[i, "job_ref"], invoices.at[i, "link_method"] = job["job_ref"], "Matched on customer and date"
            taken.add(job["job_ref"])
            log.fixed(
                "invoice_link",
                SOURCE,
                inv["row"],
                inv["invoice_no"],
                f"Linked to job {job['job_ref']} ({job['customer']}, {rules.day_text(job['date'], '%d/%m')}) "
                "by customer, date and job type",
            )

    # Void invoices point at the same job as their replacement when the contact and description agree.
    job_customer = jobs.set_index("job_ref")["customer_id"]
    invoices["customer_id"] = invoices["job_ref"].map(job_customer)
    return invoices


def attach_customers_to_unlinked(invoices: pd.DataFrame, customers: pd.DataFrame, log: IssueLog) -> pd.DataFrame:
    """Invoices with no job still belong to a customer when the contact name is unambiguous."""
    invoices = invoices.copy()
    for i, inv in invoices[invoices["job_ref"].isna() & (invoices["status_given"] != "Void")].iterrows():
        matches = customers[customers["name"].map(lambda n, c=inv["contact"]: bool(c) and names_compatible(c, n))]
        if len(matches) == 1:
            invoices.at[i, "customer_id"] = matches["customer_id"].iat[0]
        # An undated sterling invoice has no euro amount, so show it in sterling.
        if inv["currency"] == "GBP" and pd.isna(inv["gross_eur"]) and pd.notna(inv["gross"]):
            amount = f"£{inv['gross']:,.2f}"
        else:
            amount = f"€{inv['gross_eur'] or 0:,.2f}"
        log.review(
            "unlinked_invoice",
            SOURCE,
            inv["row"],
            inv["invoice_no"],
            f"{inv['contact'] or 'No contact'}, {inv['description']}, {amount}: "
            "no matching job found",
        )
    return invoices


def fill_job_types_from_invoices(jobs: pd.DataFrame, invoices: pd.DataFrame, log: IssueLog) -> pd.DataFrame:
    """A job with a blank or unclear job type takes it from its invoice's description."""
    jobs = jobs.copy()
    desc = invoices.dropna(subset=["job_ref"]).set_index("job_ref")["description"]
    for i, job in jobs[jobs["job_type"].isna()].iterrows():
        job_type = rules.classify_job_type(desc.get(job["job_ref"], ""))
        if job_type:
            jobs.at[i, "job_type"] = job_type
            log.fixed(
                "job_type",
                job["source"],
                job["row"],
                job["job_ref"],
                f'Blank job type taken from its invoice: "{desc[job["job_ref"]]}" = {job_type}',
            )
        else:
            jobs.at[i, "job_type"] = config.UNCLASSIFIED_JOB_TYPE
            if job["status"] == "Completed":
                log.review(
                    "unknown_job_type",
                    job["source"],
                    job["row"],
                    job["job_ref"],
                    f"Job for {job['customer']} on {rules.day_text(job['date'], '%d/%m')} has no job type "
                    f'(notes: "{job["notes"]}")',
                )
    return jobs


def flag_amount_outliers(invoices: pd.DataFrame, jobs: pd.DataFrame, log: IssueLog) -> pd.DataFrame:
    """Hold back invoices whose amount is far outside the usual range for the job type.

    These are not changed: only the office knows the right amount. They are left
    out of the report totals until someone checks them.
    """
    invoices = invoices.copy()
    job_type = jobs.set_index("job_ref")["job_type"]
    invoices["job_type"] = invoices["job_ref"].map(job_type)
    missing = invoices["job_type"].isna()
    invoices.loc[missing, "job_type"] = invoices.loc[missing, "description"].map(
        lambda d: rules.classify_job_type(d) or config.UNCLASSIFIED_JOB_TYPE
    )
    invoices["held_for_review"] = False
    for i, inv in invoices[invoices["status_given"] != "Void"].iterrows():
        bounds = config.PRICE_RANGE_EUR.get(inv["job_type"])
        if not bounds or inv["gross_eur"] is None:
            continue
        low, high = bounds
        if inv["gross_eur"] > 2 * high or inv["gross_eur"] < 0.5 * low:
            invoices.at[i, "held_for_review"] = True
            log.review(
                "amount_outlier",
                SOURCE,
                inv["row"],
                inv["invoice_no"],
                f"€{inv['gross_eur']:,.2f} for {inv['job_type'].lower()} is far outside the usual "
                f"€{low:,}-€{high:,}. Left out of the totals until confirmed",
            )
    return invoices


def flag_not_invoiced(jobs: pd.DataFrame, invoices: pd.DataFrame, log: IssueLog) -> pd.DataFrame:
    """Completed jobs with no invoice: money the business has earned but not asked for."""
    jobs = jobs.copy()
    billed = set(invoices["job_ref"].dropna())
    live = invoices[(invoices["status_given"] != "Void") & ~invoices["held_for_review"]]
    typical = live.groupby("job_type")["gross_eur"].median()
    jobs["invoiced"] = jobs["job_ref"].isin(billed)
    jobs["estimated_value_eur"] = None
    for i, job in jobs[(jobs["status"] == "Completed") & ~jobs["invoiced"]].iterrows():
        value = typical.get(job["job_type"])
        jobs.at[i, "estimated_value_eur"] = value
        guess = f", typically €{value:,.0f}" if value else ""
        log.review(
            "not_invoiced",
            job["source"],
            job["row"],
            job["job_ref"],
            f"{job['job_type']} for {job['customer']} on {rules.day_text(job['date'])} "
            f"was completed but never invoiced{guess}",
        )
    return jobs
