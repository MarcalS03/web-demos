"""Seeded synthetic job log for the fictional Tidewell Plumbing & Heating, autumn 2026.

The rows are what the office would have typed into the Jobs sheet by Monday 7 December 2026:
about 20 jobs a week from 7 September, the week's bookings for 7-11 December, a few
cancellations, invoices sent a day or two after the work, and payments that arrive on the day,
within terms, late, or not yet. Nothing here is real: names are drawn from small lists of common
Irish first names and surnames, and the business accounts are invented.

Modelling choices, so the numbers behave like a real small trades business:
- Workload: 17-23 jobs a week, Monday to Saturday, with the odd Sunday emergency.
- Season: boiler services peak in September and October before the heating goes on;
  emergencies and leak repairs climb in November as the weather turns.
- Hours and materials depend on the job type (a boiler service is an hour, a bathroom is days).
- Invoicing: most invoices go out the same or next day; two November jobs are forgotten.
- Payment: about a third pay by card on the day, most within the 14-day terms, some late,
  and the letting agent (the biggest account) pays at 30-50 days.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta

from .business import ENGINEERS, LAST_DAY_WORKED, SEASON_START, STORY_TODAY, TOWNS

SEED = 2026

FIRST_NAMES = [
    "Aoife",
    "Bridget",
    "Ciara",
    "Deirdre",
    "Eimear",
    "Fiona",
    "Gráinne",
    "Helen",
    "Laura",
    "Máire",
    "Niamh",
    "Orla",
    "Róisín",
    "Sinéad",
    "Una",
    "Brendan",
    "Colm",
    "Dermot",
    "Eoin",
    "Fergal",
    "Gerard",
    "Kevin",
    "Liam",
    "Martin",
    "Noel",
    "Pádraig",
    "Ronan",
    "Seán",
    "Thomas",
    "Tomás",
]
SURNAMES = [
    "Byrne",
    "Callan",
    "Carroll",
    "Clarke",
    "Connolly",
    "Duffy",
    "Dunne",
    "Farrell",
    "Gallagher",
    "Kelly",
    "Kirk",
    "Lennon",
    "Lynch",
    "McArdle",
    "McCabe",
    "McEneaney",
    "McGuinness",
    "Moore",
    "Mulligan",
    "Murphy",
    "O'Hare",
    "O'Neill",
    "Quinn",
    "Reilly",
    "Sharkey",
    "Smyth",
    "Toal",
    "Walsh",
    "Ward",
    "Woods",
]
# Business accounts (all invented). The letting agent books the most work and pays slowest.
ACCOUNTS = {
    "Harbour Lettings Ltd": ("Dundalk", 0.10),
    "The Quay Guesthouse": ("Carlingford", 0.025),
    "Saltmarsh Café & Kitchen": ("Dundalk", 0.015),
    "Fairgreen Dental Practice": ("Dundalk", 0.01),
}
TOWN_WEIGHTS = [44, 12, 8, 6, 12, 6, 12]

# Job type mix by month (September, October, November, December).
MIX = {
    "Emergency call-out": (10, 12, 18, 20),
    "Boiler service": (34, 30, 18, 14),
    "Leak & burst pipe repair": (16, 18, 24, 26),
    "New boiler installation": (5, 5, 6, 6),
    "Bathroom & shower fitting": (4, 4, 3, 2),
    "Radiators & heating controls": (16, 18, 18, 16),
}
# (low, high, step) hours on site for each job type.
HOURS = {
    "Emergency call-out": (0.5, 3.0, 0.25),
    "Boiler service": (1.0, 1.5, 0.25),
    "Leak & burst pipe repair": (1.0, 3.5, 0.25),
    "New boiler installation": (7.0, 12.0, 0.5),
    "Bathroom & shower fitting": (14.0, 32.0, 1.0),
    "Radiators & heating controls": (1.5, 5.0, 0.25),
}
# (chance of any materials, low, high) in euro ex VAT.
MATERIALS = {
    "Emergency call-out": (0.6, 8, 90),
    "Boiler service": (0.15, 6, 45),
    "Leak & burst pipe repair": (0.9, 12, 160),
    "New boiler installation": (1.0, 1150, 1950),
    "Bathroom & shower fitting": (1.0, 650, 3200),
    "Radiators & heating controls": (0.85, 25, 480),
}


@dataclass(frozen=True)
class Job:
    job_no: str
    date: date
    customer: str
    town: str
    engineer: str
    job_type: str
    hours: float | None
    materials: float | None
    status: str
    invoiced: date | None
    paid: date | None


def _pick_hours(rng: random.Random, job_type: str) -> float:
    lo, hi, step = HOURS[job_type]
    steps = int(round((hi - lo) / step))
    # Triangular: most jobs take near the short end.
    return lo + step * round(rng.triangular(0, steps, steps * 0.25))


def _pick_materials(rng: random.Random, job_type: str) -> float:
    chance, lo, hi = MATERIALS[job_type]
    if rng.random() > chance:
        return 0.0
    return round(rng.triangular(lo, hi, lo + (hi - lo) * 0.3), 2)


def _customer(rng: random.Random, households: list[tuple[str, str]]) -> tuple[str, str]:
    r = rng.random()
    for name, (town, share) in ACCOUNTS.items():
        if r < share:
            return name, town
        r -= share
    # Returning households come back about a fifth of the time.
    if households and rng.random() < 0.2:
        return rng.choice(households)
    person = (f"{rng.choice(FIRST_NAMES)} {rng.choice(SURNAMES)}", rng.choices(TOWNS, TOWN_WEIGHTS)[0])
    households.append(person)
    return person


def _invoice_and_payment(rng: random.Random, done_on: date, customer: str) -> tuple[date | None, date | None]:
    invoiced = done_on + timedelta(days=rng.choices([0, 1, 2, 3, 4], [40, 38, 12, 6, 4])[0])
    if customer == "Harbour Lettings Ltd":
        delay = rng.randint(28, 50)
    else:
        r = rng.random()
        if r < 0.34:
            delay = 0  # card on the day
        elif r < 0.84:
            delay = rng.randint(2, 14)
        elif r < 0.96:
            delay = rng.randint(15, 40)
        else:
            delay = rng.randint(41, 75)
    paid = invoiced + timedelta(days=delay)
    if invoiced > LAST_DAY_WORKED:
        return None, None
    return invoiced, (paid if paid <= LAST_DAY_WORKED else None)


def generate_jobs(seed: int = SEED) -> list[Job]:
    rng = random.Random(seed)
    households: list[tuple[str, str]] = []
    jobs: list[Job] = []
    day = SEASON_START
    last_booked_day = STORY_TODAY + timedelta(days=4)  # bookings up to Friday 11 December
    while day <= last_booked_day:
        month_index = min(day.month - 9, 3)
        weekday = day.weekday()
        if weekday == 6:
            count = 1 if rng.random() < 0.35 else 0  # Sunday: emergencies only
        elif weekday == 5:
            count = rng.randint(1, 3)
        else:
            count = rng.randint(3, 5)
        if day >= STORY_TODAY:
            count = rng.randint(2, 4) if weekday < 5 else 0  # the diary for the week ahead
        for _ in range(count):
            if weekday == 6:
                job_type = "Emergency call-out"
            else:
                types = list(MIX)
                job_type = rng.choices(types, [MIX[t][month_index] for t in types])[0]
            customer, town = _customer(rng, households)
            engineer = rng.choices(ENGINEERS, [36, 34, 30])[0]
            if day >= STORY_TODAY:
                status, hours, materials, invoiced, paid = "Booked", None, None, None, None
            elif rng.random() < 0.03 and job_type != "Emergency call-out":
                status, hours, materials, invoiced, paid = "Cancelled", None, None, None, None
            else:
                status = "Done"
                hours = _pick_hours(rng, job_type)
                materials = _pick_materials(rng, job_type)
                invoiced, paid = _invoice_and_payment(rng, day, customer)
            jobs.append(Job("", day, customer, town, engineer, job_type, hours, materials, status, invoiced, paid))
        day += timedelta(days=1)

    # Two November jobs the office forgot to invoice: the sheet should catch them.
    forgotten = [
        i for i, j in enumerate(jobs) if j.status == "Done" and date(2026, 11, 9) <= j.date <= date(2026, 11, 20)
    ]
    for i in rng.sample(forgotten, 2):
        j = jobs[i]
        jobs[i] = Job(
            j.job_no, j.date, j.customer, j.town, j.engineer, j.job_type, j.hours, j.materials, j.status, None, None
        )

    return [
        Job(
            f"TW-{301 + n:04d}",
            j.date,
            j.customer,
            j.town,
            j.engineer,
            j.job_type,
            j.hours,
            j.materials,
            j.status,
            j.invoiced,
            j.paid,
        )
        for n, j in enumerate(jobs)
    ]
