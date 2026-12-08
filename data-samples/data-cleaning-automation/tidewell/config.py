"""Business reference data and paths shared by the data generator and the cleaning pipeline.

Everything here describes the (fictional) business, not how to clean data:
the services it sells, the VAT rate it charges, the towns it covers and the
exchange rates it uses for jobs over the border in Newry.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

BUSINESS_NAME = "Tidewell Plumbing & Heating"

# ----------------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------------
PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"
CLEAN_DIR = PROJECT_DIR / "output"
REPORT_DIR = PROJECT_DIR / "report"

# The four exports the office sends over, one per tool they use.
RAW_FILES = {
    "office_sheet": "jobs_jun-aug_office-spreadsheet.xlsx",
    "booking_app": "jobs_sep-nov_booking-app.csv",
    "invoices": "invoices_accounting-export.csv",
    "bank": "bank_payments.csv",
}

# ----------------------------------------------------------------------------
# Period covered by the sample data
# ----------------------------------------------------------------------------
PERIOD_START = date(2026, 6, 1)
PERIOD_END = date(2026, 11, 30)
# The day the exports were taken. Invoice ageing ("days overdue") is measured from here.
EXPORT_DATE = date(2026, 12, 7)
# The office switched from a shared spreadsheet to a booking app on this day.
# Jobs from the switch-over week were typed into both, which creates cross-source duplicates.
BOOKING_APP_START = date(2026, 9, 1)

# ----------------------------------------------------------------------------
# Money
# ----------------------------------------------------------------------------
# Irish reduced VAT rate for repair and maintenance work on property.
VAT_RATE = 0.135
# Card and bank transfer terms printed on every invoice.
PAYMENT_TERMS_DAYS = 14

# Jobs in Newry (Northern Ireland) are invoiced in sterling.
# Monthly EUR-per-GBP rates used to convert them. These are illustrative round
# figures for the fictional business, not official ECB reference rates.
EUR_PER_GBP = {
    "2026-06": 1.17,
    "2026-07": 1.17,
    "2026-08": 1.16,
    "2026-09": 1.16,
    "2026-10": 1.15,
    "2026-11": 1.15,
    "2026-12": 1.15,
}

# ----------------------------------------------------------------------------
# Services (the six on the Tidewell website), with typical price ranges incl. VAT
# ----------------------------------------------------------------------------
JOB_TYPES = [
    "Emergency call-out",
    "Boiler service",
    "Leak & burst pipe repair",
    "New boiler installation",
    "Bathroom & shower fitting",
    "Radiators & heating controls",
]
UNCLASSIFIED_JOB_TYPE = "Unclassified"

# (lowest, highest) gross price in EUR for each job type. Used to spot amounts
# that are far outside what a job of that type ever costs.
PRICE_RANGE_EUR = {
    "Emergency call-out": (95, 420),
    "Boiler service": (120, 120),
    "Leak & burst pipe repair": (85, 560),
    "New boiler installation": (2450, 4600),
    "Bathroom & shower fitting": (950, 8200),
    "Radiators & heating controls": (180, 1150),
}

# ----------------------------------------------------------------------------
# Service area
# ----------------------------------------------------------------------------
# Canonical town name -> Eircode / postcode routing keys that belong to it.
TOWNS = {
    "Dundalk": ["A91"],
    "Blackrock": ["A91"],
    "Carlingford": ["A91"],
    "Castlebellingham": ["A91"],
    "Ardee": ["A92"],
    "Dunleer": ["A92"],
    "Drogheda": ["A92"],
    "Newry": ["BT34", "BT35"],
}
# The main town of each Eircode / postcode routing area. A blank town is filled from
# this only when the customer's other records do not say which town it is.
ROUTING_AREA_TOWN = {"A91": "Dundalk", "A92": "Drogheda", "BT34": "Newry", "BT35": "Newry"}
# Towns whose customers are invoiced in GBP.
GBP_TOWNS = {"Newry"}
