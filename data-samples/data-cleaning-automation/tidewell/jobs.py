"""Step 2 and 3 for jobs: clean every field, then remove duplicates and match customers."""

from __future__ import annotations

from datetime import date, datetime

import pandas as pd

from . import config, rules
from .customers import customer_table, match_customers
from .quality import IssueLog

ENGINEERS = ["Declan Hanratty", "Aoife McCann", "Ciarán Toner"]
APP_STATUS = {"completed": "Completed", "cancelled": "Cancelled", "no_access": "No access"}
# The booking app's own service labels are a column mapping, not a fix.
APP_SERVICE_LABELS = {
    "Emergency",
    "Boiler Service",
    "Leak/Burst Pipe",
    "Boiler Install",
    "Bathroom",
    "Heating & Radiators",
}


def _record_id(row) -> str:
    return rules.clean_text(row["job_id"]) or f"sheet row {row['row']}"


def _is_standard_date(value, source: str) -> bool:
    """Whether the date was written the way its tool normally writes dates."""
    if source == "Office spreadsheet":
        return isinstance(value, datetime)
    text = rules.clean_text(value)
    return len(text) == 19 and text[4] == "-" and text[10] == "T"


def clean_jobs(raw: pd.DataFrame, log: IssueLog) -> pd.DataFrame:
    """Clean every field of the combined job rows, logging each change."""
    out = []
    for _, r in raw.iterrows():
        source, row = r["source"], int(r["row"])
        rid = _record_id(r)
        rec = {
            "source": source,
            "row": row,
            "job_id": rules.clean_text(r["job_id"]) or None,
            "customer_raw": r["customer"],
        }

        day = rules.parse_date(r["date"])
        if day is None:
            log.review("date_unreadable", source, row, rid, f'Date "{rules.clean_text(r["date"])}" could not be read')
        elif not _is_standard_date(r["date"], source):
            log.fixed("date", source, row, rid, f'Date "{rules.clean_text(r["date"])}" read as {day:%d/%m/%Y}')
        rec["date"] = day

        raw_name = "" if rules.is_blank(r["customer"]) else str(r["customer"])
        name = rules.clean_person_name(raw_name)
        if name != raw_name:
            log.fixed("name", source, row, rid, f'Name "{raw_name}" tidied to "{name}"')
        rec["customer"] = name

        raw_street = "" if rules.is_blank(r["street"]) else str(r["street"])
        street = rules.clean_street(raw_street)
        if street != raw_street:
            log.fixed("address", source, row, rid, f'Address "{raw_street}" tidied to "{street}"')
        rec["street"] = street

        code = rules.clean_eircode(r["eircode"])
        raw_code = rules.clean_text(r["eircode"])
        if raw_code and code != raw_code:
            log.fixed("eircode", source, row, rid, f'Eircode "{raw_code}" formatted as "{code}"')
        rec["eircode"] = code

        town = rules.clean_town(r["town"])
        raw_town = rules.clean_text(r["town"])
        if raw_town and town != raw_town:
            log.fixed("town", source, row, rid, f'Town "{raw_town}" standardised to "{town}"')
        rec["town"] = town

        job_text, notes = rules.clean_text(r["job_text"]), rules.clean_text(r["notes"])
        if source == "Booking app":
            status = APP_STATUS.get(rules.clean_text(r["status_text"]).lower(), "Completed")
            job_type = rules.classify_job_type(job_text, notes)
            if job_type and job_text not in APP_SERVICE_LABELS:
                log.fixed(
                    "job_type", source, row, rid, f'Service "{job_text}" with note "{notes}" mapped to {job_type}'
                )
        else:
            status = rules.job_status(job_text, notes)
            if status != "Completed":
                log.fixed("status", source, row, rid, f'"{job_text or notes}" recorded as status {status}')
            job_type = rules.classify_job_type(job_text, notes)
            if job_type and job_text != job_type:
                log.fixed("job_type", source, row, rid, f'Job "{job_text}" mapped to {job_type}')
        rec["job_type"] = job_type
        rec["status"] = status
        rec["engineer"] = rules.clean_engineer(r["engineer"], ENGINEERS)
        rec["notes"] = notes
        rec["_raw"] = tuple(
            rules.clean_text(v) if not isinstance(v, datetime) else v.isoformat()
            for v in r.drop(["source", "row"]).tolist()
        )
        out.append(rec)
    return _with_none(pd.DataFrame(out))


def _with_none(df: pd.DataFrame) -> pd.DataFrame:
    """Use None, not NaN, for missing text, so plain truth tests work."""
    for col in ("job_id", "town", "eircode", "job_type", "engineer"):
        df[col] = pd.Series([rules.text_or_none(v) for v in df[col]], index=df.index, dtype=object)
    return df


def drop_exact_duplicates(jobs: pd.DataFrame, log: IssueLog) -> pd.DataFrame:
    """Rows that repeat an earlier row of the same export field for field."""
    dup = jobs.duplicated(subset=["source", "_raw"], keep="first")
    first_rows = jobs.drop_duplicates(subset=["source", "_raw"]).set_index(["source", "_raw"])["row"]
    for _, r in jobs[dup].iterrows():
        original = first_rows[(r["source"], r["_raw"])]
        what = "copy-pasted twice" if r["source"] == "Office spreadsheet" else "exported twice"
        log.fixed("duplicate", r["source"], r["row"], _record_id(r), f"Same job as row {original}, {what}")
    return jobs[~dup].drop(columns="_raw").reset_index(drop=True)


def fill_towns(jobs: pd.DataFrame, log: IssueLog) -> pd.DataFrame:
    """Fill blank towns from the customer's other records, else from the Eircode area."""
    jobs = jobs.copy()
    known = jobs.dropna(subset=["town"]).groupby("customer_id")["town"].agg(lambda s: s.mode().iat[0])
    for i, r in jobs[jobs["town"].map(rules.text_or_none).isna()].iterrows():
        rid = _record_id(r)
        if r["customer_id"] in known.index:
            town, how = known[r["customer_id"]], "from the same customer's other jobs"
        elif isinstance(r["eircode"], str) and r["eircode"].split(" ")[0] in config.ROUTING_AREA_TOWN:
            key = r["eircode"].split(" ")[0]
            town, how = config.ROUTING_AREA_TOWN[key], f"from the Eircode area ({key})"
        else:
            log.review("town_unknown", r["source"], r["row"], rid, f"No town or Eircode for {r['street']}")
            continue
        jobs.at[i, "town"] = town
        log.fixed("town", r["source"], r["row"], rid, f"Blank town filled in as {town}, {how}")
    return jobs


def drop_switchover_doubles(jobs: pd.DataFrame, log: IssueLog) -> pd.DataFrame:
    """Jobs typed into both the old spreadsheet and the booking app during the switch-over week.

    The booking app is the record from 1 September, so its copy is kept.
    """
    app = jobs[jobs["source"] == "Booking app"]
    app_keys = {(r.customer_id, r.date): r.job_id for r in app.itertuples()}
    drop = []
    for i, r in jobs[(jobs["source"] == "Office spreadsheet")].iterrows():
        if r["date"] is None or r["date"] < config.BOOKING_APP_START:
            continue
        match = app_keys.get((r["customer_id"], r["date"]))
        if match:
            drop.append(i)
            log.fixed(
                "duplicate",
                r["source"],
                r["row"],
                _record_id(r),
                f"Also in the booking app as {match} (switch-over week), booking app copy kept",
            )
    return jobs.drop(index=drop).reset_index(drop=True)


def drop_repeated_job_ids(jobs: pd.DataFrame, log: IssueLog) -> pd.DataFrame:
    dup = jobs["job_id"].notna() & jobs.duplicated(subset=["job_id"], keep="first")
    for _, r in jobs[dup].iterrows():
        log.fixed("duplicate", r["source"], r["row"], r["job_id"], f"Job {r['job_id']} appears twice, first kept")
    return jobs[~dup].reset_index(drop=True)


def log_customer_merges(jobs: pd.DataFrame, customers: pd.DataFrame, log: IssueLog) -> None:
    names = customers.set_index("customer_id")["name"]
    for _, r in jobs.iterrows():
        best = names[r["customer_id"]]
        if rules.name_key(r["customer"]) != rules.name_key(best):
            log.fixed(
                "customer_merge",
                r["source"],
                r["row"],
                _record_id(r),
                f'"{r["customer"]}" is the same customer as "{best}" ({r["customer_id"]})',
            )


def assign_job_refs(jobs: pd.DataFrame) -> pd.DataFrame:
    """Every job gets a reference: its booking-app ID, or "SH-" plus its spreadsheet row."""
    jobs = jobs.copy()
    jobs["job_ref"] = [r.job_id if isinstance(r.job_id, str) else f"SH-{r.row:03d}" for r in jobs.itertuples()]
    return jobs


def build_jobs(raw: pd.DataFrame, log: IssueLog) -> tuple[pd.DataFrame, pd.DataFrame]:
    jobs = clean_jobs(raw, log)
    jobs = drop_exact_duplicates(jobs, log)
    jobs = drop_repeated_job_ids(jobs, log)
    jobs["customer_id"] = match_customers(jobs)
    jobs = drop_switchover_doubles(jobs, log)
    # Re-number customers after removing the doubles, so IDs have no gaps.
    jobs["customer_id"] = match_customers(jobs)
    jobs = fill_towns(jobs, log)
    customers = customer_table(jobs)
    log_customer_merges(jobs, customers, log)
    jobs = assign_job_refs(jobs)
    jobs = jobs.sort_values(["date", "job_ref"], key=lambda s: s.fillna(date.min) if s.name == "date" else s)
    return jobs.reset_index(drop=True), customers
