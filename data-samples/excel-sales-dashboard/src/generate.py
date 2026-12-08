"""Generate one year of synthetic till sales for the fictional Saltmarsh Café & Kitchen.

Everything here is invented. The numbers are seeded, so the same seed always gives
the same data, and every modelling choice is written down below so a reader can see
exactly how "realistic" was faked.

How a day is built
------------------
1. Daytime receipts (8:00-17:00, Sunday 9:00-16:00) start from ``DAY_BASE`` and are
   scaled by the month (``MONTH_FACTOR``: quiet January, busy July/August, a December
   bump), the weekday (``WEEKDAY_FACTOR``: Saturday brunch is the peak), public holidays
   and a little day-to-day noise (log-normal, sigma 0.12, standing in for weather).
2. Each receipt gets a time from an hourly profile with a breakfast and a lunch peak,
   shifted later at weekends (brunch).
3. The basket depends on the time of day (breakfast, lunch or coffee & bakes) and on the
   party size; warm dishes sell better in winter and cold drinks and oysters in summer.
4. Supper runs Thursday to Saturday (18:00-21:30). Tables order starters, mains,
   desserts and wine, or the €42 Supper Club set menu; December adds party bookings.
5. About 0.5% of receipts get a later same-day refund of one line.

The café is closed on 1 January, 25-26 December and on 24 January 2025, the day of
Storm Éowyn's nationwide red warning.

The clean result of this module (``generate_sales``) is the ground truth. The messy
till exports a real owner would hand over are made from it by ``make_exports``.
"""

from __future__ import annotations

import datetime as dt
import unicodedata

import numpy as np
import pandas as pd

from menu import BY_NAME

SEED = 20250101
YEAR = 2025
NEW_TILL_FROM = dt.date(2025, 7, 1)

DAY_BASE = 52  # daytime receipts on an average day before scaling
SUPPER_BASE = 8  # supper tables on an average Thursday-Saturday night

MONTH_FACTOR = {1: 0.74, 2: 0.80, 3: 0.92, 4: 1.00, 5: 1.06, 6: 1.14,
                7: 1.26, 8: 1.24, 9: 1.02, 10: 0.94, 11: 0.90, 12: 1.10}
# Monday=0 ... Sunday=6
WEEKDAY_FACTOR = {0: 0.74, 1: 0.76, 2: 0.84, 3: 0.94, 4: 1.08, 5: 1.48, 6: 1.24}
SUPPER_WEEKDAY_FACTOR = {3: 0.75, 4: 1.05, 5: 1.25}

CLOSED = {dt.date(2025, 1, 1), dt.date(2025, 1, 24), dt.date(2025, 12, 25), dt.date(2025, 12, 26)}
# Irish public holidays in 2025 that the café opens on, with their uplift.
HOLIDAYS = {
    dt.date(2025, 2, 3): 1.25,   # St Brigid's Day
    dt.date(2025, 3, 17): 1.55,  # St Patrick's Day
    dt.date(2025, 4, 21): 1.30,  # Easter Monday
    dt.date(2025, 5, 5): 1.25,   # May bank holiday
    dt.date(2025, 6, 2): 1.25,   # June bank holiday
    dt.date(2025, 8, 4): 1.30,   # August bank holiday
    dt.date(2025, 10, 27): 1.20,  # October bank holiday
    dt.date(2025, 12, 24): 1.35,  # Christmas Eve
}

# Share of daytime receipts that start in each hour (index = hour of day).
WEEKDAY_HOURS = {8: 0.09, 9: 0.15, 10: 0.14, 11: 0.10, 12: 0.15, 13: 0.15, 14: 0.10, 15: 0.08, 16: 0.04}
SATURDAY_HOURS = {8: 0.05, 9: 0.11, 10: 0.18, 11: 0.17, 12: 0.15, 13: 0.14, 14: 0.10, 15: 0.07, 16: 0.03}
SUNDAY_HOURS = {9: 0.12, 10: 0.19, 11: 0.18, 12: 0.16, 13: 0.15, 14: 0.11, 15: 0.09}

HOT_DRINKS = {"Flat White": 0.32, "Americano": 0.19, "Latte": 0.15, "Cappuccino": 0.13,
              "Pot of Tea": 0.15, "Hot Chocolate": 0.06}
BAKES = {"Fruit Scone, Jam & Cream": 0.45, "Lemon Drizzle Slice": 0.55}
BREAKFAST = {"The Saltmarsh Full Irish": 0.30, "Smoked Haddock Benedict": 0.14,
             "Avocado & Poached Eggs": 0.18, "Buttermilk Pancakes": 0.14,
             "Cooley Oat Porridge": 0.10, "Bay Breakfast Bap": 0.14}
LUNCH = {"Saltmarsh Seafood Chowder": 0.25, "Beer-Battered Hake & Chips": 0.23,
         "Clogherhead Crab Toastie": 0.17, "Soup of the Day": 0.13,
         "Beetroot & Goat's Cheese Salad": 0.12, "Carlingford Oysters": 0.10}
LUNCH_DRINKS = {"Flat White": 0.22, "Americano": 0.12, "Pot of Tea": 0.10,
                "Sparkling Water": 0.24, "Fresh Orange Juice": 0.12,
                "Glass of House Wine": 0.12, "Craft Beer": 0.08}
SUPPER_STARTERS = {"Smoked Mackerel Pâté": 0.45, "Steamed Mussels": 0.55}
SUPPER_MAINS = {"Cooley Lamb Rump": 0.33, "Pan-Roast Hake": 0.33,
                "Wild Mushroom & Barley Risotto": 0.20, "Steamed Mussels": 0.14}

# Seasonal swing in product choice: weight multiplier = 1 + amplitude * winterness,
# where winterness is +1 in mid-January and -1 in mid-July.
SEASONAL_AMPLITUDE = {
    "Soup of the Day": 0.45, "Saltmarsh Seafood Chowder": 0.25, "Hot Chocolate": 0.60,
    "Cooley Oat Porridge": 0.50, "Pot of Tea": 0.15,
    "Carlingford Oysters": -0.45, "Beetroot & Goat's Cheese Salad": -0.40,
    "Fresh Orange Juice": -0.40, "Sparkling Water": -0.30, "Craft Beer": -0.35,
}


def _winterness(day: dt.date) -> float:
    return float(np.cos(2 * np.pi * (day.timetuple().tm_yday - 15) / 365))


def _pick(rng: np.random.Generator, weights: dict[str, float], day: dt.date) -> str:
    names = list(weights)
    w = np.array([weights[n] * max(0.05, 1 + SEASONAL_AMPLITUDE.get(n, 0) * _winterness(day))
                  for n in names])
    return names[rng.choice(len(names), p=w / w.sum())]


def _party_size(rng: np.random.Generator, probs: dict[int, float]) -> int:
    sizes = list(probs)
    return int(sizes[rng.choice(len(sizes), p=np.array(list(probs.values())))])


def _daytime_basket(rng, day: dt.date, minute: int) -> list[str]:
    """Items on one daytime receipt; ``minute`` counts from midnight."""
    weekend = day.weekday() >= 5
    breakfast_until = (12 * 60 + 30) if weekend else (11 * 60 + 30)
    items: list[str] = []
    if minute < breakfast_until:
        if rng.random() < (0.22 if weekend else 0.40):  # coffee to go
            for _ in range(_party_size(rng, {1: 0.75, 2: 0.25})):
                items.append(_pick(rng, HOT_DRINKS, day))
            if rng.random() < 0.30:
                items.append(_pick(rng, BAKES, day))
            return items
        for _ in range(_party_size(rng, {1: 0.56, 2: 0.34, 3: 0.06, 4: 0.04})):
            if rng.random() < 0.86:
                items.append(_pick(rng, BREAKFAST, day))
            if rng.random() < 0.90:
                items.append(_pick(rng, HOT_DRINKS, day))
            if rng.random() < 0.14 * (1 - 0.4 * _winterness(day)):
                items.append("Fresh Orange Juice")
    elif minute >= 12 * 60 and minute < 16 * 60 + 30 and rng.random() > 0.27:
        for _ in range(_party_size(rng, {1: 0.54, 2: 0.36, 3: 0.06, 4: 0.04})):
            items.append(_pick(rng, LUNCH, day))
            if rng.random() < 0.62:
                items.append(_pick(rng, LUNCH_DRINKS, day))
        if rng.random() < 0.18:
            items.append(_pick(rng, BAKES, day))
    else:  # coffee & bakes between and after meals
        for _ in range(_party_size(rng, {1: 0.66, 2: 0.28, 3: 0.06})):
            items.append(_pick(rng, HOT_DRINKS, day))
            if rng.random() < 0.55:
                items.append(_pick(rng, BAKES, day))
    if rng.random() < (0.07 if day.weekday() == 5 else 0.03):
        items.append("Sourdough Loaf to Take Home")
    return items


def _supper_basket(rng, day: dt.date) -> list[str]:
    covers = _party_size(rng, {2: 0.64, 3: 0.12, 4: 0.17, 5: 0.03, 6: 0.04})
    if day.month == 12 and day.day <= 23 and rng.random() < 0.15:
        covers += int(rng.integers(3, 7))  # Christmas party table
    items: list[str] = []
    if rng.random() < (0.50 if day.month == 12 else 0.34):
        items += ["Supper Club Set Menu"] * covers
    else:
        for _ in range(covers):
            if rng.random() < 0.58:
                items.append(_pick(rng, SUPPER_STARTERS, day))
            items.append(_pick(rng, SUPPER_MAINS, day))
            if rng.random() < 0.44:
                items.append("Sticky Toffee Pudding")
    if rng.random() < 0.48:
        items += ["Bottle of House Wine"] * max(1, covers // 2)
    else:
        items += ["Glass of House Wine"] * int(rng.binomial(covers, 0.45))
        items += ["Craft Beer"] * int(rng.binomial(covers, 0.18))
    if rng.random() < 0.30:
        items.append("Sparkling Water")
    items += [_pick(rng, HOT_DRINKS, day) for _ in range(int(rng.binomial(covers, 0.20)))]
    return items


def _lines(receipt: str, when: dt.datetime, items: list[str], payment: str) -> list[dict]:
    """Collapse a basket into one line per product, as the till prints it."""
    counts: dict[str, int] = {}
    for item in items:
        counts[item] = counts.get(item, 0) + 1
    out = []
    for item, qty in counts.items():
        price = BY_NAME[item].price
        out.append({"receipt": receipt, "timestamp": when, "item": item, "qty": qty,
                    "unit_price": price, "line_total": round(price * qty, 2), "payment": payment})
    return out


def _days(year: int):
    day = dt.date(year, 1, 1)
    while day.year == year:
        yield day
        day += dt.timedelta(days=1)


def generate_sales(seed: int = SEED) -> pd.DataFrame:
    """Return the ground-truth line items: one row per product per receipt, refunds included."""
    rng = np.random.default_rng(seed)
    rows: list[dict] = []
    old_no, new_no = 48_211, 1  # the new till starts numbering again from 1
    for day in _days(YEAR):
        if day in CLOSED:
            continue
        new_till = day >= NEW_TILL_FROM

        def next_receipt() -> str:
            nonlocal old_no, new_no
            if new_till:
                new_no += 1
                return f"SM-{new_no:06d}"
            old_no += 1
            return str(old_no)

        scale = MONTH_FACTOR[day.month] * HOLIDAYS.get(day, 1.0) * rng.lognormal(0, 0.12)
        hours = {5: SATURDAY_HOURS, 6: SUNDAY_HOURS}.get(day.weekday(), WEEKDAY_HOURS)
        n_day = int(rng.poisson(DAY_BASE * WEEKDAY_FACTOR[day.weekday()] * scale))
        hour_list = list(hours)
        hour_p = np.array(list(hours.values()))
        starts = sorted(int(rng.choice(hour_list, p=hour_p / hour_p.sum())) * 60 + int(rng.integers(0, 60))
                        for _ in range(n_day))
        events = [("day", m) for m in starts]
        if day.weekday() in SUPPER_WEEKDAY_FACTOR:
            n_sup = int(rng.poisson(SUPPER_BASE * SUPPER_WEEKDAY_FACTOR[day.weekday()] * scale
                                    * (1.25 if day.month == 12 else 1.0)))
            # Bills are paid at the end of the meal, 19:00-22:00.
            events += [("supper", 19 * 60 + int(rng.integers(0, 180))) for _ in range(n_sup)]
        events.sort(key=lambda e: e[1])
        for kind, minute in events:
            items = _supper_basket(rng, day) if kind == "supper" else _daytime_basket(rng, day, minute)
            if not items:
                continue
            second = int(rng.integers(0, 60)) if new_till else 0  # the old till printed HH:MM only
            when = dt.datetime.combine(day, dt.time(minute // 60, minute % 60, second))
            cash_share = 0.20 if not new_till else 0.14
            payment = "Cash" if rng.random() < cash_share else "Card"
            receipt_lines = _lines(next_receipt(), when, items, payment)
            rows += receipt_lines
            if rng.random() < 0.005:  # refund one line later the same day
                line = receipt_lines[int(rng.integers(0, len(receipt_lines)))]
                later = min(when + dt.timedelta(minutes=int(rng.integers(5, 90))),
                            dt.datetime.combine(day, dt.time(23, 0)))
                rows.append({"receipt": next_receipt(), "timestamp": later, "item": line["item"],
                             "qty": -1, "unit_price": line["unit_price"],
                             "line_total": -line["unit_price"], "payment": payment})
    df = pd.DataFrame(rows)
    df["till"] = np.where(df["timestamp"].dt.date >= NEW_TILL_FROM, "new", "old")
    return df


# ---------------------------------------------------------------------------
# Making the mess
# ---------------------------------------------------------------------------

OLD_HEADER = ["Receipt No", "Date", "Time", "Item", "Qty", "Unit Price", "Line Total", "Payment"]
NEW_HEADER = ["receipt_id", "date", "time", "product", "quantity", "price", "amount", "tender"]
RESAVED_MONTH = 9  # the September export was opened and re-saved in Excel by hand


def _strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def _name_variant(rng, name: str) -> str:
    """A hand-typed or till-button variant of a product name."""
    choice = int(rng.integers(0, 6))
    if choice == 0:
        return name.lower()
    if choice == 1:
        return name.upper()
    if choice == 2:
        return name + "  "
    if choice == 3:
        return name.replace("&", "and") if "&" in name else name.title()
    if choice == 4:
        return _strip_accents(name).replace(" ", "  ", 1)
    return " " + name.title()


def _money(value: float, old_till: bool) -> str:
    if old_till:
        return f"€{value:.2f}" if value >= 0 else f"-€{-value:.2f}"
    return f"{value:g}"


def make_exports(truth: pd.DataFrame, seed: int = SEED) -> dict[str, list[list[str]]]:
    """Turn the ground truth into the twelve monthly CSV exports, with realistic mess.

    The mess, all of which ``clean.py`` has to undo:
    - two tills with different headers, receipt numbers, item names and number formats
      (old till: short button labels and prices like "€3.70"; new till: full names, "3.7");
    - three date formats: DD/MM/YYYY (old till), YYYY-MM-DD (new till) and DD-Mon-YY
      in the September file, which was re-saved through Excel;
    - inconsistent product names (case, spacing, "&" vs "and", missing accents);
    - duplicated rows: the March export repeats 28 February, the October export repeats
      30 September, and about 0.3% of lines were sent twice by a till sync glitch;
    - blank rows, and a TOTAL footer row at the end of each old-till file;
    - three test lines rung through when the new till was installed on 1 July;
    - refunds, as negative quantities (the new till also prefixes "Refund - ").
    """
    rng = np.random.default_rng(seed + 1)
    t = truth.copy()
    t["month"] = t["timestamp"].dt.month
    files: dict[str, list[list[str]]] = {}
    for month in range(1, 13):
        part = t[t["month"] == month]
        if month == 3:
            part = pd.concat([t[t["timestamp"].dt.date == dt.date(YEAR, 2, 28)], part])
        if month == 10:
            part = pd.concat([t[t["timestamp"].dt.date == dt.date(YEAR, 9, 30)], part])
        old_till = month < NEW_TILL_FROM.month
        rows: list[list[str]] = [OLD_HEADER if old_till else NEW_HEADER]
        if month == NEW_TILL_FROM.month:
            for i, item in enumerate(["TEST ITEM", "TEST ITEM", "test - void"], start=0):
                rows.append(["SM-000000" if i < 2 else "SM-000001", "2025-07-01", f"07:4{i}:00",
                             item, "1", "0.01", "0.01", "Card"])
        for rec in part.itertuples(index=False):
            ts: dt.datetime = rec.timestamp
            if old_till:
                name = BY_NAME[rec.item].old_till_label
                date_s, time_s = ts.strftime("%d/%m/%Y"), ts.strftime("%H:%M")
            else:
                name = rec.item
                if month == RESAVED_MONTH:
                    date_s = ts.strftime("%d-%b-%y")
                else:
                    date_s = ts.strftime("%Y-%m-%d")
                time_s = ts.strftime("%H:%M:%S")
            if rng.random() < 0.06:
                name = _name_variant(rng, name)
            if rec.qty < 0 and not old_till:
                name = "Refund - " + name
            row = [rec.receipt, date_s, time_s, name, str(rec.qty), _money(rec.unit_price, old_till),
                   _money(rec.line_total, old_till), rec.payment if rng.random() > 0.03 else rec.payment.upper()]
            rows.append(row)
            if rng.random() < 0.003:
                rows.append(list(row))
            if rng.random() < 0.002:
                rows.append([""] * len(row))
        if old_till:
            total = part["line_total"].sum()
            rows.append(["TOTAL", "", "", "", "", "", _money(round(total, 2), True), ""])
        files[f"saltmarsh-till-{YEAR}-{month:02d}.csv"] = rows
    return files
