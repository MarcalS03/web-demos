"""Seeded generator for the synthetic Tidewell exports.

The generator works in two steps:

1. It simulates six months of the (fictional) business as clean "ground truth":
   customers, jobs, invoices and the payments that reached the bank.
2. It writes that truth out the way four real office tools would, and injects
   the kinds of mess those tools produce. Every kind of mess and how often it
   happens is listed in ``MESS`` below, so the sample is fully documented.

The same seed always produces byte-identical files, so the cleaning pipeline's
results (and the numbers in the README) are reproducible. The tests import
``build_truth`` to check the pipeline against the truth it should recover.
"""

from __future__ import annotations

import csv
import random
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

from . import config
from .xlsx import make_reproducible

DEFAULT_SEED = 2026

# ----------------------------------------------------------------------------
# How often each kind of mess is injected (probability per record or field).
# ----------------------------------------------------------------------------
MESS = {
    # Names and addresses, as typed by different people in different tools
    "name_typo": 0.07,  # swapped, dropped or doubled letter; fada (accent) dropped
    "name_case": 0.10,  # ALL CAPS or all lower case
    "name_surname_first": 0.05,  # "Murphy, Mary"
    "name_initial": 0.04,  # "M. Murphy"
    "name_title": 0.04,  # "Mrs Mary Murphy"
    "extra_spaces": 0.10,  # leading, trailing or doubled spaces
    "address_abbrev": 0.30,  # "Rd", "St.", "Ave" instead of the full word
    "address_typo": 0.03,  # a typo in the street name
    "town_variant": 0.15,  # "DUNDALK", "Dundalk, Co. Louth", "Dundlak"
    "town_blank": 0.07,
    "eircode_blank_sheet": 0.45,  # the old spreadsheet rarely had Eircodes
    "eircode_blank_app": 0.20,
    "eircode_format": 0.30,  # lower case or no space
    # Structure
    "sheet_duplicate_row": 0.025,  # copy-pasted rows in the shared spreadsheet
    "app_duplicate_row": 0.015,  # the booking app exported a job twice
    "switchover_double_entry": 0.80,  # switch-over week jobs typed into both tools
    "invoice_duplicate_row": 0.02,  # invoice exported twice
    "job_type_blank": 0.03,
    "app_other_type": 0.08,  # booking app job saved as "Other" with a note
    "contact_blank": 0.02,  # invoice with no contact name
    "reference_missing_app": 0.10,  # invoice for an app job without the job ID
    "reference_text_sheet": 0.60,  # invoice for a spreadsheet job: free-text reference
    # Money
    "money_symbol": 0.25,  # "€1,234.50" or "£95.00" instead of 1234.5
    "money_eu_format": 0.08,  # "1.234,50"
    "total_only": 0.15,  # only the gross total, net and VAT left blank
    "net_only": 0.08,  # only the net amount and rate, total left blank
    "vat_rate_format": 0.30,  # "0.135", "13.5", "13.5% incl." instead of "13.5%"
    "vat_typo": 0.01,  # VAT amount does not add up to the total
    "currency_blank": 0.20,
    "invoice_not_reconciled": 0.15,  # paid in the bank but still "Awaiting payment"
    "payment_no_reference": 0.12,  # bank payment without the invoice number
}

# A few deliberate one-off problems the pipeline must catch rather than fix.
FORGOTTEN_INVOICES = 6  # completed jobs that were never invoiced
AMOUNT_TYPOS = 1  # an invoice keyed with an extra zero
REISSUED_INVOICES = 2  # invoice voided and re-issued under a new number
ANONYMOUS_PAYMENTS = 2  # bank credits that cannot be traced to anyone

FIRST_NAMES = [
    "Mary",
    "Siobhán",
    "Aoife",
    "Niamh",
    "Sinéad",
    "Gráinne",
    "Áine",
    "Orla",
    "Ciara",
    "Róisín",
    "Catherine",
    "Bridget",
    "Eileen",
    "Margaret",
    "Anne",
    "Deirdre",
    "Fiona",
    "Emma",
    "Sarah",
    "Laura",
    "Patrick",
    "Seán",
    "Ciarán",
    "Declan",
    "Pádraig",
    "Eoin",
    "Conor",
    "Liam",
    "Niall",
    "Brendan",
    "Michael",
    "John",
    "Kevin",
    "Thomas",
    "Dermot",
    "Colm",
    "Fergal",
    "Tadhg",
    "Oisín",
    "Darragh",
    "Gerard",
    "Noel",
    "Paul",
    "Brian",
]
SURNAMES = [
    "Murphy",
    "Kelly",
    "Byrne",
    "Ryan",
    "O'Brien",
    "Walsh",
    "O'Neill",
    "McArdle",
    "McCann",
    "Duffy",
    "Clarke",
    "Rafferty",
    "Mulligan",
    "Hanratty",
    "Quinn",
    "Boyle",
    "McKenna",
    "Callan",
    "Gallagher",
    "Doyle",
    "Reilly",
    "Kavanagh",
    "Brennan",
    "Daly",
    "Carroll",
    "McMahon",
    "Moore",
    "Smyth",
    "Connolly",
    "Matthews",
    "Sheridan",
    "Finnegan",
    "Lennon",
    "Toner",
    "Mackin",
    "Dunne",
    "Farrell",
    "McGuinness",
    "Hughes",
    "Woods",
]
STREETS = [
    "Castle Road",
    "Marsh Lane",
    "Church Street",
    "Bridge Street",
    "Hill Street",
    "Oaklands Park",
    "Bayview Avenue",
    "Seaview Close",
    "Mill Road",
    "Station Road",
    "Ard na Mara",
    "Cois Abhann",
    "Radharc na Mara",
    "Harbour Drive",
    "Meadow Court",
    "Riverside Terrace",
    "Willow Crescent",
    "Beech Park",
    "Chapel Lane",
    "Green Road",
    "Abbey Court",
    "Fairgreen Terrace",
    "Ashfield Drive",
    "Rosemount Avenue",
    "Strand Road",
]
ABBREVIATIONS = {
    "Road": ["Rd", "Rd."],
    "Street": ["St", "St."],
    "Avenue": ["Ave", "Av."],
    "Park": ["Pk"],
    "Close": ["Cl."],
    "Lane": ["Ln"],
    "Drive": ["Dr", "Dr."],
    "Terrace": ["Tce"],
    "Crescent": ["Cres"],
    "Court": ["Ct"],
}
TOWN_WEIGHTS = {
    "Dundalk": 0.52,
    "Blackrock": 0.09,
    "Carlingford": 0.05,
    "Castlebellingham": 0.05,
    "Ardee": 0.08,
    "Dunleer": 0.04,
    "Drogheda": 0.11,
    "Newry": 0.06,
}
TOWN_VARIANTS = {
    "Dundalk": ["DUNDALK", "dundalk", "Dundalk, Co. Louth", "Dundalk Co Louth", "Dundlak"],
    "Blackrock": ["BLACKROCK", "Blackrock, Dundalk", "blackrock"],
    "Carlingford": ["CARLINGFORD", "Carlingford Co. Louth", "Carlinford"],
    "Castlebellingham": ["Castlebellingham Co Louth", "Castle Bellingham", "castlebellingham"],
    "Ardee": ["ARDEE", "Ardee, Co. Louth", "ardee"],
    "Dunleer": ["DUNLEER", "Dunleer Co. Louth"],
    "Drogheda": ["DROGHEDA", "Drogheda, Co. Louth", "Droghedda", "drogheda"],
    "Newry": ["NEWRY", "Newry, Co. Down", "Newry BT35", "newry"],
}
ENGINEERS = ["Declan Hanratty", "Aoife McCann", "Ciarán Toner"]
BUSINESSES = [
    # (name, how many properties they own, weight of being picked for a job)
    ("Harbour Lettings Ltd", 6, 6.0),
    ("Saltmarsh Café & Kitchen", 1, 2.5),
    ("Cooley Guesthouse", 1, 2.0),
]
EIRCODE_CHARS = "ACDEFHKNPRTVWXY0123456789"

# How each job type is written down by each tool, so the pipeline has to map them.
SHEET_JOB_TEXT = {
    "Emergency call-out": [
        "emergency call out",
        "EMERGENCY",
        "emergency - no heat",
        "call out (urgent)",
        "emerg callout",
    ],
    "Boiler service": [
        "boiler service",
        "Boiler Service",
        "annual service",
        "BS",
        "service - oil boiler",
        "gas boiler service",
    ],
    "Leak & burst pipe repair": [
        "leak under sink",
        "burst pipe attic",
        "leak repair",
        "Burst pipe",
        "fix leak - kitchen",
    ],
    "New boiler installation": ["new boiler", "new combi fitted", "boiler install", "boiler replacement"],
    "Bathroom & shower fitting": ["bathroom refit", "new shower fitted", "en-suite", "shower install"],
    "Radiators & heating controls": [
        "rads bled + TRVs",
        "new radiator",
        "power flush",
        "heating controls",
        "radiator valves",
    ],
}
APP_JOB_TYPES = {
    "Emergency call-out": "Emergency",
    "Boiler service": "Boiler Service",
    "Leak & burst pipe repair": "Leak/Burst Pipe",
    "New boiler installation": "Boiler Install",
    "Bathroom & shower fitting": "Bathroom",
    "Radiators & heating controls": "Heating & Radiators",
}
APP_OTHER_NOTES = {
    "Emergency call-out": ["no heat or hot water, urgent"],
    "Boiler service": ["yearly service for oil boiler"],
    "Leak & burst pipe repair": ["water coming through ceiling", "dripping tap + pipe"],
    "New boiler installation": ["swap old boiler for combi"],
    "Bathroom & shower fitting": ["replace shower valve", "tiling + new shower tray"],
    "Radiators & heating controls": ["power flush system", "smart thermostat fit"],
}
# Notes that do not say what the job was: these jobs cannot be classified.
UNCLEAR_NOTES = ["see email", "customer to confirm", "job type?"]
INVOICE_DESCRIPTIONS = {
    "Emergency call-out": ["Emergency call-out", "Emergency call-out incl. parts", "Out of hours call-out"],
    "Boiler service": ["Annual boiler service", "Boiler service & safety check"],
    "Leak & burst pipe repair": ["Leak repair", "Burst pipe repair", "Leak detection and repair"],
    "New boiler installation": ["Supply & fit new boiler", "Combi boiler installation"],
    "Bathroom & shower fitting": ["Bathroom refit", "Shower installation", "En-suite fit-out"],
    "Radiators & heating controls": ["Radiator replacement", "Power flush", "Heating controls upgrade"],
}

# Job mix per month (relative weights), following the seasons: services pick up in
# autumn, and November's cold snap brings emergencies and burst pipes.
TYPE_WEIGHTS = {
    6: [10, 18, 16, 6, 7, 10],
    7: [9, 16, 15, 5, 8, 9],
    8: [9, 18, 15, 5, 8, 10],
    9: [11, 30, 14, 6, 5, 14],
    10: [13, 34, 15, 7, 4, 17],
    11: [22, 30, 24, 7, 3, 16],
}
# Average jobs per weekday in each month.
JOBS_PER_DAY = {6: 2.6, 7: 2.3, 8: 2.4, 9: 3.0, 10: 3.3, 11: 3.7}
COLD_SNAP = (date(2026, 11, 16), date(2026, 11, 22))


@dataclass
class Customer:
    customer_id: str
    name: str
    is_business: bool
    addresses: list[tuple[int, str, str, str]]  # (house number, street, town, eircode)


@dataclass
class Job:
    job_key: str  # internal ID for the truth tables only, never written to an export
    day: date
    start: time
    customer_id: str
    address_index: int
    job_type: str
    engineer: str
    status: str  # Completed, Cancelled, No access
    gross: float = 0.0  # in the invoice currency
    currency: str = "EUR"
    app_job_id: str | None = None


@dataclass
class Invoice:
    number: int
    job_key: str
    customer_id: str
    issued: date
    currency: str
    gross: float
    net: float
    vat: float
    description: str
    paid_on: date | None
    status: str = "Paid"  # true status at export time: Paid, Unpaid or Void
    replaced_by: int | None = None


@dataclass
class Payment:
    day: date
    amount: float
    currency: str
    invoice_number: int | None
    customer_id: str | None
    kind: str = "customer"  # customer, anonymous, non-customer


@dataclass
class Truth:
    seed: int
    customers: dict[str, Customer]
    jobs: list[Job]
    invoices: list[Invoice]
    payments: list[Payment]
    forgotten_jobs: list[str] = field(default_factory=list)
    amount_typo_invoices: list[int] = field(default_factory=list)
    anonymous_payment_invoices: list[int] = field(default_factory=list)
    # Filled in when the exports are written: which job each office-spreadsheet row holds.
    sheet_rows: dict[int, str] = field(default_factory=dict)


# ----------------------------------------------------------------------------
# Step 1: simulate the business
# ----------------------------------------------------------------------------


def _eircode(rng: random.Random, town: str) -> str:
    key = rng.choice(config.TOWNS[town])
    if key.startswith("BT"):
        # UK postcode, e.g. "BT35 6PZ"
        return f"{key} {rng.randint(1, 9)}{rng.choice('ABDEFGHJLNPQRSTUWXYZ')}{rng.choice('ABDEFGHJLNPQRSTUWXYZ')}"
    return f"{key} " + "".join(rng.choice(EIRCODE_CHARS) for _ in range(4))


def _address(rng: random.Random, used: set[tuple[int, str, str]]) -> tuple[int, str, str, str]:
    while True:
        town = rng.choices(list(TOWN_WEIGHTS), weights=list(TOWN_WEIGHTS.values()))[0]
        key = (rng.randint(1, 140), rng.choice(STREETS), town)
        if key not in used:
            used.add(key)
            return (*key, _eircode(rng, town))


def _price(rng: random.Random, job_type: str) -> float:
    """Gross price in EUR, on the round numbers a small trades business quotes."""
    if job_type == "Boiler service":
        return 120.0
    if job_type == "Emergency call-out":
        return 95.0 + 45 * rng.choices(range(8), weights=[30, 26, 18, 10, 7, 4, 3, 2])[0]
    low, high = config.PRICE_RANGE_EUR[job_type]
    step = 5 if high < 2000 else 50
    # Skew towards the cheaper end, the way real jobs are.
    value = low + (high - low) * rng.random() ** 1.8
    return float(round(value / step) * step)


def _month_key(day: date) -> str:
    return f"{day.year}-{day.month:02d}"


def _gbp_price(eur: float, day: date) -> float:
    gbp = eur / config.EUR_PER_GBP[_month_key(day)]
    return float(round(gbp / 5) * 5) if eur < 2000 else float(round(gbp / 50) * 50)


def build_truth(seed: int = DEFAULT_SEED) -> Truth:
    rng = random.Random(seed)
    customers: dict[str, Customer] = {}
    used_addresses: set[tuple[int, str, str]] = set()

    def new_customer(name: str, is_business: bool, n_addresses: int = 1) -> Customer:
        cid = f"T{len(customers) + 1:04d}"
        addresses = [_address(rng, used_addresses) for _ in range(n_addresses)]
        if is_business:
            # Businesses are all on the Irish side of the border, invoiced in euro.
            addresses = [
                a if a[2] not in config.GBP_TOWNS else _replace_town(rng, a, used_addresses) for a in addresses
            ]
        customer = Customer(cid, name, is_business, addresses)
        customers[cid] = customer
        return customer

    businesses = [new_customer(name, True, n) for name, n, _ in BUSINESSES]
    business_weights = [w for *_, w in BUSINESSES]

    jobs: list[Job] = []
    day = config.PERIOD_START
    job_counter = 0
    while day <= config.PERIOD_END:
        weekday = day.weekday()
        if weekday < 5:
            mean = JOBS_PER_DAY[day.month]
            if COLD_SNAP[0] <= day <= COLD_SNAP[1]:
                mean *= 1.6
        elif weekday == 5:
            mean = 0.5  # Saturday: emergencies only
        else:
            mean = 0.15
        n_jobs = _poisson(rng, mean)
        for i in range(n_jobs):
            if weekday >= 5:
                job_type = "Emergency call-out"
            else:
                weights = list(TYPE_WEIGHTS[day.month])
                if COLD_SNAP[0] <= day <= COLD_SNAP[1]:
                    weights[0] *= 2.5
                    weights[2] *= 2.5
                job_type = rng.choices(config.JOB_TYPES, weights=weights)[0]

            # Who the job is for: a business, a returning customer or a new one.
            roll = rng.random()
            if roll < 0.07:
                customer = rng.choices(businesses, weights=business_weights)[0]
            elif roll < 0.27 and len(customers) > 20:
                households = [c for c in customers.values() if not c.is_business]
                customer = rng.choice(households)
            else:
                name = f"{rng.choice(FIRST_NAMES)} {rng.choice(SURNAMES)}"
                customer = new_customer(name, False)

            status = rng.choices(["Completed", "Cancelled", "No access"], weights=[93, 5, 2])[0]
            start = time(8 + (i * 2) % 9, rng.choice([0, 30]))
            job_counter += 1
            job = Job(
                job_key=f"J{job_counter:04d}",
                day=day,
                start=start,
                customer_id=customer.customer_id,
                address_index=rng.randrange(len(customer.addresses)),
                job_type=job_type,
                engineer=rng.choice(ENGINEERS),
                status=status,
            )
            eur = _price(rng, job_type)
            town = customer.addresses[job.address_index][2]
            if town in config.GBP_TOWNS:
                job.currency, job.gross = "GBP", _gbp_price(eur, day)
            else:
                job.gross = eur
            jobs.append(job)
        day += timedelta(days=1)

    # Booking-app job IDs, in booking order, for jobs from the app start date on
    # (switch-over week included).
    app_counter = 2000
    for job in jobs:
        if job.day >= config.BOOKING_APP_START:
            app_counter += 1
            job.app_job_id = f"TW-{app_counter}"

    invoices, forgotten, typo_numbers, reissued_numbers = _build_invoices(rng, jobs)
    payments, anonymous_invoices = _build_payments(rng, invoices)
    truth = Truth(seed, customers, jobs, invoices, payments)
    truth.forgotten_jobs = forgotten
    truth.amount_typo_invoices = typo_numbers
    truth.anonymous_payment_invoices = anonymous_invoices
    return truth


def _replace_town(rng: random.Random, address, used):
    while address[2] in config.GBP_TOWNS:
        address = _address(rng, used)
    return address


def _poisson(rng: random.Random, mean: float) -> int:
    # Knuth's method; fine for the small means used here.
    limit, k, p = pow(2.718281828459045, -mean), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def _split_vat(gross: float) -> tuple[float, float]:
    net = round(gross / (1 + config.VAT_RATE), 2)
    return net, round(gross - net, 2)


def _build_invoices(rng: random.Random, jobs: list[Job]):
    completed = [j for j in jobs if j.status == "Completed"]
    # Pick the jobs nobody invoiced from the summer, when the office was busiest.
    summer = [j for j in completed if j.day.month in (7, 8, 10)]
    forgotten = sorted(j.job_key for j in rng.sample(summer, FORGOTTEN_INVOICES))

    invoices: list[Invoice] = []
    number = 10021
    to_invoice = [j for j in completed if j.job_key not in forgotten]
    to_invoice.sort(key=lambda j: (j.day, j.job_key))
    for job in to_invoice:
        delay = 0 if job.job_type in ("Boiler service", "Emergency call-out") else rng.choice([0, 0, 1, 1, 2, 3])
        issued = job.day + timedelta(days=delay)
        net, vat = _split_vat(job.gross)
        paid_on = _payment_date(rng, job, issued)
        invoices.append(
            Invoice(
                number=number,
                job_key=job.job_key,
                customer_id=job.customer_id,
                issued=issued,
                currency=job.currency,
                gross=job.gross,
                net=net,
                vat=vat,
                description=rng.choice(INVOICE_DESCRIPTIONS[job.job_type]),
                paid_on=paid_on,
                status="Paid" if paid_on else "Unpaid",
            )
        )
        number += 1
    invoices.sort(key=lambda inv: inv.number)

    # An invoice keyed with an extra zero: a big job, so it is a big mistake.
    big = [inv for inv in invoices if inv.gross >= 2000 and inv.currency == "EUR" and inv.issued.month == 11]
    typo_numbers = sorted(inv.number for inv in rng.sample(big, AMOUNT_TYPOS))

    # Invoices voided and re-issued under a new number (the first one had the wrong name on it).
    reissued_numbers = []
    candidates = [inv for inv in invoices if inv.issued.month in (9, 10) and inv.number not in typo_numbers]
    for original in rng.sample(candidates, REISSUED_INVOICES):
        replacement = Invoice(
            number=number,
            job_key=original.job_key,
            customer_id=original.customer_id,
            issued=original.issued + timedelta(days=2),
            currency=original.currency,
            gross=original.gross,
            net=original.net,
            vat=original.vat,
            description=original.description,
            paid_on=max(original.paid_on, original.issued + timedelta(days=2)) if original.paid_on else None,
            status=original.status,
        )
        number += 1
        original.status, original.paid_on, original.replaced_by = "Void", None, replacement.number
        invoices.append(replacement)
        reissued_numbers.append(original.number)
    return invoices, forgotten, typo_numbers, sorted(reissued_numbers)


def _payment_date(rng: random.Random, job: Job, issued: date) -> date | None:
    if job.job_type in ("Boiler service", "Emergency call-out") and rng.random() < 0.7:
        return issued  # paid by card on the day
    roll = rng.random()
    if roll < 0.04:
        return None  # never paid (yet)
    if roll < 0.80:
        delay = rng.randint(1, config.PAYMENT_TERMS_DAYS)
    else:
        delay = rng.randint(config.PAYMENT_TERMS_DAYS + 1, 60)
    paid = issued + timedelta(days=delay)
    return paid if paid <= config.EXPORT_DATE else None


def _build_payments(rng: random.Random, invoices: list[Invoice]):
    payments = [
        Payment(inv.paid_on, inv.gross, inv.currency, inv.number, inv.customer_id)
        for inv in invoices
        if inv.paid_on is not None and inv.status == "Paid"
    ]
    # Two customers paid without any reference, so the payment cannot be traced.
    traceable = [p for p in payments if p.day.month == 11 and p.currency == "EUR"]
    anonymous = sorted(rng.sample(traceable, ANONYMOUS_PAYMENTS), key=lambda p: p.invoice_number)
    for p in anonymous:
        p.kind = "anonymous"
    # Money in that is not from customers at all.
    payments.append(Payment(date(2026, 7, 14), 1850.00, "EUR", None, None, "non-customer"))
    payments.append(Payment(date(2026, 9, 30), 2.17, "EUR", None, None, "non-customer"))
    payments.append(Payment(date(2026, 10, 2), 3000.00, "EUR", None, None, "non-customer"))
    payments.sort(key=lambda p: (p.day, p.invoice_number or 0))
    return payments, [p.invoice_number for p in anonymous]


# ----------------------------------------------------------------------------
# Step 2: write the exports, with mess
# ----------------------------------------------------------------------------


class Mess:
    """Helpers that make a clean value messy, all driven by one seeded RNG."""

    def __init__(self, rng: random.Random):
        self.rng = rng

    def chance(self, key: str) -> bool:
        return self.rng.random() < MESS[key]

    def typo(self, text: str) -> str:
        rng = self.rng
        folded = text.translate(str.maketrans("áéíóúÁÉÍÓÚ", "aeiouAEIOU"))
        if folded != text and rng.random() < 0.5:
            return folded
        letters = [i for i, ch in enumerate(text) if ch.isalpha()]
        i = rng.choice(letters[1:-1] or letters)
        kind = rng.choice(["swap", "drop", "double"])
        if kind == "swap" and i + 1 < len(text) and text[i + 1].isalpha():
            return text[:i] + text[i + 1] + text[i] + text[i + 2 :]
        if kind == "drop":
            return text[:i] + text[i + 1 :]
        return text[:i] + text[i] + text[i:]

    def spaces(self, text: str) -> str:
        rng = self.rng
        kind = rng.choice(["lead", "trail", "double"])
        if kind == "lead":
            return " " + text
        if kind == "trail":
            return text + "  "
        return text.replace(" ", "  ", 1)

    def person_name(self, name: str, is_business: bool) -> str:
        if is_business:
            if self.chance("name_case"):
                name = name.upper()
            if self.rng.random() < 0.25:
                name = name.replace(" Ltd", " Limited").replace("Café", "Cafe").replace(" & ", " and ")
            return self.spaces(name) if self.chance("extra_spaces") else name
        first, last = name.split(" ", 1)
        if self.chance("name_typo"):
            if self.rng.random() < 0.5:
                first = self.typo(first)
            else:
                last = self.typo(last)
        if self.chance("name_initial"):
            text = f"{first[0]}. {last}"
        elif self.chance("name_surname_first"):
            text = f"{last}, {first}"
        else:
            text = f"{first} {last}"
        if self.chance("name_title"):
            text = self.rng.choice(["Mrs ", "Mr ", "Ms "]) + text
        if self.chance("name_case"):
            text = text.upper() if self.rng.random() < 0.5 else text.lower()
        if self.chance("extra_spaces"):
            text = self.spaces(text)
        return text

    def street(self, number: int, street: str) -> str:
        if self.chance("address_typo"):
            words = street.split(" ")
            words[0] = self.typo(words[0])
            street = " ".join(words)
        if self.chance("address_abbrev"):
            *head, last = street.split(" ")
            if last in ABBREVIATIONS:
                street = " ".join([*head, self.rng.choice(ABBREVIATIONS[last])])
        text = f"{number} {street}"
        if self.chance("name_case"):
            text = text.lower()
        if self.chance("extra_spaces"):
            text = self.spaces(text)
        return text

    def town(self, town: str) -> str:
        if self.chance("town_blank"):
            return ""
        if self.chance("town_variant"):
            return self.rng.choice(TOWN_VARIANTS[town])
        return town

    def eircode(self, code: str, blank_key: str) -> str:
        if self.chance(blank_key):
            return ""
        if self.chance("eircode_format"):
            return code.replace(" ", "") if self.rng.random() < 0.5 else code.lower()
        return code

    def money(self, value: float, currency: str) -> str:
        """A money amount as some tool or person might have typed it."""
        if self.chance("money_eu_format"):
            text = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            return text
        if self.chance("money_symbol"):
            symbol = "£" if currency == "GBP" else "€"
            return f"{symbol}{value:,.2f}"
        text = f"{value:.2f}"
        return text.rstrip("0").rstrip(".") if self.rng.random() < 0.3 else text


def _short_name(customer: Customer) -> str:
    """How people abbreviate a customer in references: the surname, or a business's first word."""
    words = customer.name.split(" ")
    return words[0] if customer.is_business else words[-1]


def _sheet_date(mess: Mess, day: date):
    """The shared spreadsheet's Date column: mostly real dates, some typed as text."""
    roll = mess.rng.random()
    if roll < 0.70:
        return datetime.combine(day, time())
    if roll < 0.85:
        return day.strftime("%d/%m/%Y")
    if roll < 0.93:
        return f"{day.day}/{day.month}/{day.strftime('%y')}"
    if roll < 0.97:
        return f"{day.day} {day.strftime('%b %Y')}"
    suffix = {1: "st", 2: "nd", 3: "rd", 21: "st", 22: "nd", 23: "rd", 31: "st"}.get(day.day, "th")
    return f"{day.day}{suffix} {day.strftime('%B')}"


def write_office_sheet(truth: Truth, mess: Mess, path: Path) -> None:
    rng = mess.rng
    switch_end = config.BOOKING_APP_START + timedelta(days=4)
    rows = []
    month = None
    for job in truth.jobs:
        # From the switch-over, jobs live in the booking app; most switch-over-week jobs were typed into the sheet too.
        if job.day >= config.BOOKING_APP_START and not (
            job.day < switch_end and mess.chance("switchover_double_entry")
        ):
            continue
        if job.day.month != month:
            month = job.day.month
            rows.append([job.day.strftime("%B").upper()] + [None] * 7)  # month separator row
        customer = truth.customers[job.customer_id]
        number, street, town, eircode = customer.addresses[job.address_index]
        if mess.chance("job_type_blank"):
            job_text = ""
        else:
            job_text = rng.choice(SHEET_JOB_TEXT[job.job_type])
        notes = ""
        if job.status == "Cancelled":
            job_text, notes = (f"CANCELLED - {job_text}" if job_text else "CANCELLED"), "cust cancelled"
        elif job.status == "No access":
            notes = rng.choice(["no access", "no answer at door", "NO ACCESS - rebook"])
        elif rng.random() < 0.08:
            notes = rng.choice(["call before arriving", "parts ordered", "dog in garden", "side gate"])
        row = [
            _sheet_date(mess, job.day),
            mess.person_name(customer.name, customer.is_business),
            mess.street(number, street),
            mess.town(town),
            mess.eircode(eircode, "eircode_blank_sheet"),
            job_text,
            job.engineer.split(" ")[0] if rng.random() < 0.85 else "".join(w[0] for w in job.engineer.split(" ")),
            notes,
        ]
        rows.append(row)
        truth.sheet_rows[len(rows) + 2] = job.job_key  # title row and header row come first
        if mess.chance("sheet_duplicate_row"):
            rows.append(list(row))
            truth.sheet_rows[len(rows) + 2] = job.job_key
        if rng.random() < 0.012:
            rows.append([None] * 8)  # a stray blank row

    wb = Workbook()
    ws = wb.active
    ws.title = "Jobs 2026"
    ws.append(["Tidewell jobs 2026 - DO NOT DELETE ROWS"])
    ws["A1"].font = Font(bold=True)
    ws.append(["Date", "Customer", "Address", "Town", "Eircode", "Job", "Engineer", "Notes"])
    for cell in ws[2]:
        cell.font = Font(bold=True)
    for row in rows:
        ws.append(row)
    for cell in ws["A"][2:]:
        if isinstance(cell.value, datetime):
            cell.number_format = "DD/MM/YYYY"
    for col, width in zip("ABCDEFGH", (12, 26, 28, 20, 11, 24, 11, 22), strict=True):
        ws.column_dimensions[col].width = width
    # Fixed workbook metadata so the file is byte-for-byte reproducible.
    fixed = datetime(2026, 12, 7, 9, 0, 0)
    wb.properties.creator = "Tidewell office"
    wb.properties.created = fixed
    wb.properties.modified = fixed
    wb.save(path)
    make_reproducible(path, fixed)


def write_booking_app(truth: Truth, mess: Mess, path: Path) -> None:
    rng = mess.rng
    header = [
        "job_id",
        "scheduled_start",
        "customer_full_name",
        "address_line_1",
        "town",
        "eircode",
        "service_type",
        "technician",
        "status",
        "notes",
    ]
    status_codes = {"Completed": "completed", "Cancelled": "cancelled", "No access": "no_access"}
    rows = []
    for job in truth.jobs:
        if job.app_job_id is None:
            continue
        customer = truth.customers[job.customer_id]
        number, street, town, eircode = customer.addresses[job.address_index]
        notes = ""
        service = APP_JOB_TYPES[job.job_type]
        if mess.chance("job_type_blank"):
            service, notes = "Other", rng.choice(UNCLEAR_NOTES)
        elif mess.chance("app_other_type"):
            service, notes = "Other", rng.choice(APP_OTHER_NOTES[job.job_type])
        row = [
            job.app_job_id,
            datetime.combine(job.day, job.start).isoformat(),
            mess.person_name(customer.name, customer.is_business),
            mess.street(number, street),
            mess.town(town),
            mess.eircode(eircode, "eircode_blank_app"),
            service,
            job.engineer,
            status_codes[job.status],
            notes,
        ]
        rows.append(row)
        if mess.chance("app_duplicate_row"):
            rows.append(list(row))
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def _invoice_date_text(mess: Mess, day: date) -> str:
    roll = mess.rng.random()
    if roll < 0.87:
        return day.strftime("%d/%m/%Y")
    if roll < 0.97:
        return day.isoformat()
    return f"{day.day} {day.strftime('%b %Y')}"


def _vat_rate_text(mess: Mess, total_only: bool) -> str:
    if total_only:
        return "13.5% incl."
    if mess.chance("vat_rate_format"):
        return mess.rng.choice(["0.135", "13.5", "13.5 %"])
    return "13.5%"


def write_invoices(truth: Truth, mess: Mess, path: Path) -> None:
    rng = mess.rng
    jobs = {j.job_key: j for j in truth.jobs}
    header = [
        "Invoice #",
        "Date",
        "Contact",
        "Reference",
        "Description",
        "Net",
        "VAT rate",
        "VAT",
        "Total",
        "Currency",
        "Status",
        "Paid on",
    ]
    # Invoices the bookkeeper could have marked paid: the payment arrived with a usable reference.
    bank_paid = {p.invoice_number for p in truth.payments if p.invoice_number and p.kind == "customer"}
    rows = []
    for inv in truth.invoices:
        job = jobs[inv.job_key]
        customer = truth.customers[inv.customer_id]
        contact = "" if mess.chance("contact_blank") else mess.person_name(customer.name, customer.is_business)
        if job.app_job_id:
            if mess.chance("reference_missing_app"):
                reference = ""
            elif rng.random() < 0.15:
                reference = rng.choice([job.app_job_id.replace("-", " "), job.app_job_id.lower()])
            else:
                reference = job.app_job_id
        elif mess.chance("reference_text_sheet"):
            surname = _short_name(customer)
            reference = rng.choice(
                [
                    f"{surname} {job.job_type.split(' ')[0].lower()}",
                    f"job {job.day.day}/{job.day.month}",
                    f"{surname} - {job.day.strftime('%d/%m')}",
                ]
            )
        else:
            reference = ""

        gross = inv.gross * 10 if inv.number in truth.amount_typo_invoices else inv.gross
        net, vat = _split_vat(gross)
        total_only = mess.chance("total_only")
        net_only = not total_only and mess.chance("net_only")
        net_text = "" if total_only else mess.money(net, inv.currency)
        vat_text = "" if (total_only or net_only) else mess.money(vat, inv.currency)
        if vat_text and mess.chance("vat_typo"):
            vat_text = mess.money(round(vat + rng.choice([-10, 10, 1.35]), 2), inv.currency)
        total_text = "" if net_only else mess.money(gross, inv.currency)

        if inv.currency == "GBP":
            currency = "" if mess.chance("currency_blank") else "GBP"
            if not currency and "£" not in total_text + net_text:
                # A sterling invoice with a blank currency always keeps its £ sign.
                if total_text:
                    total_text = f"£{gross:,.2f}"
                else:
                    net_text = f"£{net:,.2f}"
        else:
            currency = "" if mess.chance("currency_blank") else rng.choice(["EUR", "EUR", "EUR", "€"])

        if inv.status == "Void":
            status, paid_on = "Void", ""
        elif inv.status == "Paid" and inv.number in bank_paid and not mess.chance("invoice_not_reconciled"):
            status, paid_on = rng.choice(["Paid", "Paid", "PAID", "paid "]), inv.paid_on.strftime("%d/%m/%Y")
        else:
            overdue = inv.issued + timedelta(days=config.PAYMENT_TERMS_DAYS) < config.EXPORT_DATE
            status = "Overdue" if overdue and rng.random() < 0.5 else rng.choice(["Awaiting payment", "Sent"])
            paid_on = ""

        row = [
            f"INV-{inv.number}",
            _invoice_date_text(mess, inv.issued),
            contact,
            reference,
            inv.description,
            net_text,
            _vat_rate_text(mess, total_only),
            vat_text,
            total_text,
            currency,
            status,
            paid_on,
        ]
        rows.append(row)
        if mess.chance("invoice_duplicate_row"):
            rows.append(list(row))
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def write_bank(truth: Truth, mess: Mess, path: Path) -> None:
    rng = mess.rng
    header = ["Date", "Details", "Amount", "Currency"]
    rows = []
    for p in truth.payments:
        if p.kind == "non-customer":
            details = {
                1850.00: "REVENUE COMMISSIONERS REFUND",
                2.17: "CREDIT INTEREST",
                3000.00: "TRANSFER FROM SAVINGS 4471",
            }[p.amount]
        elif p.kind == "anonymous":
            details = rng.choice(["LODGEMENT", "PAYMENT THANK YOU"])
        else:
            customer = truth.customers[p.customer_id]
            surname = _short_name(customer).upper().replace("'", "")
            initial = customer.name[0].upper()
            if mess.chance("payment_no_reference"):
                details = rng.choice([f"TFR {initial} {surname}", f"{surname} PLUMBING", f"BOI {initial} {surname}"])
            else:
                details = rng.choice(
                    [
                        f"CARD PAYMENT INV-{p.invoice_number}",
                        f"TFR {initial} {surname} INV{p.invoice_number}",
                        f"{surname} {p.invoice_number}",
                        f"SEPA CREDIT {initial} {surname} REF INV {p.invoice_number}",
                    ]
                )
        rows.append([p.day.strftime("%d %b %Y"), details, f"{p.amount:.2f}", p.currency])
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def generate(raw_dir: Path = config.RAW_DIR, seed: int = DEFAULT_SEED) -> Truth:
    """Write the four raw exports into ``raw_dir`` and return the ground truth behind them."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    truth = build_truth(seed)
    # A separate RNG for the mess, so changing a mess rate never changes the business itself.
    mess = Mess(random.Random(seed + 1))
    write_office_sheet(truth, mess, raw_dir / config.RAW_FILES["office_sheet"])
    write_booking_app(truth, mess, raw_dir / config.RAW_FILES["booking_app"])
    write_invoices(truth, mess, raw_dir / config.RAW_FILES["invoices"])
    write_bank(truth, mess, raw_dir / config.RAW_FILES["bank"])
    return truth
