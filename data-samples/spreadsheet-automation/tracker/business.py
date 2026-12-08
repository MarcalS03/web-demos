"""Reference data for the fictional Tidewell Plumbing & Heating: services, prices, people and settings.

Everything the workbook's Price list and Settings sheets hold is defined here once, so the
data generator, the workbook builder and the plain-Python reference calculation all agree.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

BUSINESS_NAME = "Tidewell Plumbing & Heating"


@dataclass(frozen=True)
class Service:
    """One line of the price list. Prices are ex VAT.

    A job is charged: fixed fee + hours beyond the included hours x hourly rate + materials.
    """

    job_type: str
    fixed_fee: float
    hours_included: float
    hourly_rate: float
    note: str


# The six services on the trades demo site. The fixed fees are set so that the prices the site
# quotes including 13.5% VAT come out exactly: €95 call-out, €120 boiler service, leak repairs
# from €85 and radiator work from €180.
PRICE_LIST = [
    Service("Emergency call-out", 83.70, 0.5, 60.0, "€95 incl. VAT covers the first 30 minutes"),
    Service("Boiler service", 105.73, 0.0, 0.0, "Fixed price, €120 incl. VAT"),
    Service("Leak & burst pipe repair", 74.89, 1.0, 55.0, "From €85 incl. VAT, first hour included"),
    Service("New boiler installation", 950.00, 8.0, 55.0, "Fitting package; the boiler is charged as materials"),
    Service("Bathroom & shower fitting", 0.00, 0.0, 50.0, "Quoted by the hour plus materials"),
    Service("Radiators & heating controls", 158.59, 2.0, 55.0, "From €180 incl. VAT, first two hours included"),
]
SERVICES = {s.job_type: s for s in PRICE_LIST}
JOB_TYPES = [s.job_type for s in PRICE_LIST]

# The same three engineers as the data clean-up sample.
ENGINEERS = ["Declan Hanratty", "Aoife McCann", "Ciarán Toner"]
TOWNS = ["Dundalk", "Blackrock", "Carlingford", "Castlebellingham", "Ardee", "Dunleer", "Drogheda"]

# Work status, typed by the office. Payment state is worked out from the invoice and paid dates.
STATUSES = ["Booked", "Done", "Cancelled"]

# Settings sheet values.
VAT_RATE = 0.135  # Irish reduced rate for repair and maintenance work on property
PAYMENT_TERMS_DAYS = 14
INVOICE_WITHIN_DAYS = 2  # a finished job with no invoice after this many days is flagged

# The sample covers the autumn season. "Today" in the story is Monday 7 December 2026,
# the morning the office looks at last week's report.
SEASON_START = date(2026, 9, 7)  # a Monday: the first week in the report's week picker
LAST_DAY_WORKED = date(2026, 12, 6)
STORY_TODAY = date(2026, 12, 7)
DEFAULT_REPORT_WEEK = date(2026, 11, 30)
WEEKS_IN_PICKER = 52

# Capacity of the Jobs sheet: formulas and named ranges are laid down this far.
JOBS_HEADER_ROW = 4
JOBS_FIRST_ROW = 5
JOBS_CAPACITY = 1000
JOBS_LAST_ROW = JOBS_FIRST_ROW + JOBS_CAPACITY - 1


def week_start(d: date) -> date:
    """The Monday of the week a date falls in (Excel: d - WEEKDAY(d, 3))."""
    return d - timedelta(days=d.weekday())


def picker_weeks() -> list[date]:
    return [SEASON_START + timedelta(weeks=i) for i in range(WEEKS_IN_PICKER)]
