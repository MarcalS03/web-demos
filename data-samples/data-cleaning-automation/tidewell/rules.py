"""Cleaning rules: small, pure functions that each fix one kind of mess.

Every function takes one raw value and returns the cleaned value (or ``None``
when the value cannot be read). None of them touch a DataFrame, so each rule
can be tested on its own, and the pipeline decides what to do with a ``None``.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from . import config

# ----------------------------------------------------------------------------
# Generic text
# ----------------------------------------------------------------------------


def is_blank(value) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and value != value:  # NaN
        return True
    return isinstance(value, str) and value.strip() == ""


def text_or_none(value) -> str | None:
    """A non-blank string, or None. Turns pandas' NaN and empty strings into None."""
    return None if is_blank(value) else str(value)


def clean_text(value) -> str:
    """Trim and collapse whitespace. Blank values become an empty string."""
    if is_blank(value):
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def fold(text: str) -> str:
    """Lower case with accents removed, for comparing values ("Siobhán" == "siobhan")."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()


# ----------------------------------------------------------------------------
# Dates
# ----------------------------------------------------------------------------

_MONTHS = {
    name: i
    for i, names in enumerate(
        [
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        ],
        start=1,
    )
    for name in names
}
_EXCEL_EPOCH = date(1899, 12, 30)


def parse_date(value, default_year: int = config.PERIOD_END.year) -> date | None:
    """Read a date written in any of the ways the office tools write them.

    Day-first throughout, as everywhere in Ireland. Handles real date cells,
    Excel serial numbers, "03/07/2026", "3/7/26", "2026-07-03", "2026-07-03T09:30:00",
    "3 Jul 2026" and "3rd July" (no year: ``default_year`` is used).
    """
    if is_blank(value):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)):
        if 20000 < value < 80000:  # Excel serial number
            return _EXCEL_EPOCH + timedelta(days=int(value))
        return None
    text = clean_text(value).lower()

    # ISO, optionally with a time: 2026-07-03 or 2026-07-03T09:30:00
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[t ]\d{1,2}:\d{2}(?::\d{2})?)?", text)
    if m:
        return _safe_date(int(m[1]), int(m[2]), int(m[3]))

    # Day-first numeric: 03/07/2026, 3/7/26, 3-7-2026, 3.7.2026
    m = re.fullmatch(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2}|\d{4})(?: \d{1,2}:\d{2}(?::\d{2})?)?", text)
    if m:
        year = int(m[3]) + (2000 if len(m[3]) == 2 else 0)
        return _safe_date(year, int(m[2]), int(m[1]))

    # Written month: 3 Jul 2026, 3rd July, July 3 2026
    m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)? ([a-z]+)\.?,?(?: (\d{4}))?", text)
    if m and m[2] in _MONTHS:
        return _safe_date(int(m[3] or default_year), _MONTHS[m[2]], int(m[1]))
    m = re.fullmatch(r"([a-z]+)\.? (\d{1,2})(?:st|nd|rd|th)?,?(?: (\d{4}))?", text)
    if m and m[1] in _MONTHS:
        return _safe_date(int(m[3] or default_year), _MONTHS[m[1]], int(m[2]))
    return None


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


# ----------------------------------------------------------------------------
# Money and VAT
# ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Money:
    amount: float
    currency: str | None  # "EUR", "GBP" or None when the text gives no hint


def parse_money(value) -> Money | None:
    """Read an amount such as 1234.5, "€1,234.50", "£95.00", "1.234,50" or "EUR 120".

    The decimal separator is whichever of "." or "," comes last, as long as it
    is followed by one or two digits; any other "." or "," is a thousands separator.
    """
    if is_blank(value):
        return None
    if isinstance(value, (int, float)):
        return Money(round(float(value), 2), None)
    text = clean_text(value).upper()
    currency = None
    if "£" in text or "GBP" in text or "STG" in text:
        currency = "GBP"
    elif "€" in text or "EUR" in text:
        currency = "EUR"
    negative = text.startswith("-") or (text.startswith("(") and text.endswith(")"))
    digits = re.sub(r"[^0-9.,]", "", text)
    if not digits or not re.search(r"\d", digits):
        return None
    m = re.search(r"[.,](\d{1,2})$", digits)
    if m:
        whole = re.sub(r"[.,]", "", digits[: m.start()])
        number = float(f"{whole or 0}.{m[1]}")
    else:
        number = float(re.sub(r"[.,]", "", digits))
    return Money(round(-number if negative else number, 2), currency)


def parse_currency(value) -> str | None:
    """Read a currency column: "EUR", "€", "eur", "GBP", "£", "Stg". Blank gives None."""
    text = clean_text(value).upper()
    if not text:
        return None
    if text in {"EUR", "€", "EURO", "EUROS"}:
        return "EUR"
    if text in {"GBP", "£", "STG", "STERLING", "UKP"}:
        return "GBP"
    return None


def parse_vat_rate(value) -> float | None:
    """Read a VAT rate written as "13.5%", "13.5", "0.135", "13.5 %" or "13.5% incl."."""
    if is_blank(value):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        m = re.search(r"\d+(?:[.,]\d+)?", str(value))
        if not m:
            return None
        number = float(m[0].replace(",", "."))
    rate = number / 100 if number > 1 else number
    return round(rate, 4)


def vat_is_inclusive(value) -> bool:
    """True when the VAT rate cell says the amount already includes VAT ("13.5% incl.")."""
    return "incl" in clean_text(value).lower()


@dataclass(frozen=True)
class Amounts:
    net: float
    vat: float
    gross: float
    rebuilt: bool  # at least one of the three was missing and was calculated
    vat_corrected: bool  # the VAT given did not add up and was recalculated from the total


def reconcile_amounts(net: float | None, vat: float | None, gross: float | None, rate: float | None) -> Amounts | None:
    """Work out net, VAT and gross from whichever of them were filled in.

    The gross total is what the customer is asked to pay, so when all three are
    present but do not add up, the total wins and net and VAT are recalculated.
    """
    rate = config.VAT_RATE if rate is None else rate
    if gross is not None:
        expected_net = round(gross / (1 + rate), 2)
        expected_vat = round(gross - expected_net, 2)
        if net is not None and vat is not None:
            if abs(net + vat - gross) <= 0.01 and abs(net * rate - vat) <= 0.02:
                return Amounts(net, vat, gross, False, False)
            return Amounts(expected_net, expected_vat, gross, False, True)
        return Amounts(expected_net, expected_vat, gross, True, False)
    if net is not None:
        vat_amount = vat if vat is not None else round(net * rate, 2)
        return Amounts(net, vat_amount, round(net + vat_amount, 2), True, False)
    return None


def day_text(day: date | None, fmt: str = "%d/%m/%Y") -> str:
    """A date for a message, or "an unreadable date" when it could not be read."""
    return f"{day:{fmt}}" if day else "an unreadable date"


def to_eur(amount: float, currency: str, on: date | None) -> float | None:
    """Convert an amount to euro at the business's rate for that month (None if the date is unknown)."""
    if currency == "EUR":
        return amount
    if currency == "GBP":
        if on is None:
            return None
        return round(amount * config.EUR_PER_GBP[f"{on.year}-{on.month:02d}"], 2)
    raise ValueError(f"Unknown currency: {currency}")


# ----------------------------------------------------------------------------
# Names, addresses, towns, Eircodes
# ----------------------------------------------------------------------------

_TITLES = re.compile(r"^(?:mr|mrs|ms|miss|dr)\.?\s+", re.IGNORECASE)
_BUSINESS_WORDS = re.compile(
    r"\b(?:ltd|limited|lettings|cafe|café|kitchen|guesthouse|hotel|b&b|bar|restaurant|"
    r"school|club|centre|properties|services)\b",
    re.IGNORECASE,
)


def is_business_name(name: str) -> bool:
    return bool(_BUSINESS_WORDS.search(name))


def _title_word(word: str) -> str:
    """Capitalise one word, keeping Irish name forms: O'Neill, McArdle, MacArthur."""
    if not word:
        return word
    lower = word.lower()
    if "'" in lower:
        head, _, tail = lower.partition("'")
        return head.capitalize() + "'" + tail.capitalize()
    if lower.startswith("mc") and len(lower) > 2:
        return "Mc" + lower[2:].capitalize()
    if "-" in lower:
        return "-".join(part.capitalize() for part in lower.split("-"))
    return lower.capitalize()


def clean_person_name(value) -> str:
    """Tidy a person's or business's name for display.

    Removes titles ("Mrs"), turns "Murphy, Mary" into "Mary Murphy", fixes
    ALL CAPS and lower case, and keeps accents. Initials stay as they are
    ("M. Murphy"); matching them to a full name is the customer matcher's job.
    """
    text = clean_text(value)
    if not text:
        return ""
    if is_business_name(text):
        if text.isupper() or text.islower():
            words = text.split(" ")
            text = " ".join(w if w in {"&", "and"} else _title_word(w) for w in words)
        text = re.sub(r"\bLimited\b", "Ltd", text, flags=re.IGNORECASE)
        text = re.sub(r"\bCafe\b", "Café", text, flags=re.IGNORECASE)
        return text.replace(" and ", " & ")
    text = _TITLES.sub("", text)
    if "," in text:
        last, _, first = text.partition(",")
        text = f"{first.strip()} {last.strip()}"
    if text.isupper() or text.islower():
        text = " ".join(_title_word(w) for w in text.split(" "))
    return text


def name_key(name: str) -> str:
    """A comparison key for a cleaned name: lower case, no accents, no punctuation."""
    return re.sub(r"[^a-z0-9& ]", "", fold(name).replace("'", "")).strip()


_STREET_WORDS = {
    "rd": "Road",
    "st": "Street",
    "ave": "Avenue",
    "av": "Avenue",
    "pk": "Park",
    "cl": "Close",
    "ln": "Lane",
    "dr": "Drive",
    "tce": "Terrace",
    "terr": "Terrace",
    "cres": "Crescent",
    "ct": "Court",
    "gdns": "Gardens",
    "sq": "Square",
}
_KEEP_LOWER = {"na", "an", "a", "de"}  # Irish place-name particles: "Ard na Mara"


def clean_street(value) -> str:
    """Tidy a street address: expand "Rd" to "Road", fix case, keep the house number."""
    text = clean_text(value)
    if not text:
        return ""
    words = []
    for i, raw in enumerate(text.split(" ")):
        bare = raw.rstrip(".,").lower()
        if bare in _STREET_WORDS and i > 0:
            words.append(_STREET_WORDS[bare])
        elif bare in _KEEP_LOWER and i > 1:
            words.append(bare)
        elif raw.isupper() or raw.islower():
            words.append(_title_word(raw.rstrip(",")))
        else:
            words.append(raw.rstrip(","))
    return " ".join(words)


def split_house_number(street: str) -> tuple[str, str]:
    """("12 Marsh Lane") -> ("12", "Marsh Lane"). No number gives ("", street)."""
    m = re.match(r"(\d+[a-zA-Z]?)\s+(.*)", street)
    return (m[1], m[2]) if m else ("", street)


# Spellings seen in the exports that the town list below would not catch.
_TOWN_ALIASES = {
    "dundlak": "Dundalk",
    "carlinford": "Carlingford",
    "droghedda": "Drogheda",
    "castle bellingham": "Castlebellingham",
}


def clean_town(value) -> str | None:
    """Map a town as typed ("DUNDALK", "Dundalk, Co. Louth", "Dundlak") to its canonical name.

    Returns None when the value is blank or not a town in the service area.
    """
    text = fold(clean_text(value))
    if not text:
        return None
    text = re.sub(r",?\s*(co\.?|county)\s+(louth|down|armagh)\b.*$", "", text)
    text = re.sub(r"\bbt\d+\b", "", text).strip(" ,")
    for alias, town in _TOWN_ALIASES.items():
        if alias in text:
            return town
    for town in config.TOWNS:
        if fold(town) == text or text.startswith(fold(town) + ",") or text.startswith(fold(town) + " "):
            return town
    return None


_EIRCODE = re.compile(r"^([AC-FHKNPRTV-Y]\d{2}|D6W)\s?([0-9AC-FHKNPRTV-Y]{4})$")
_UK_POSTCODE = re.compile(r"^([A-Z]{1,2}\d[A-Z\d]?)\s?(\d[A-Z]{2})$")


def clean_eircode(value) -> str | None:
    """Format an Eircode ("a91x2k7" -> "A91 X2K7") or a UK postcode ("bt356pz" -> "BT35 6PZ").

    Returns None when the value is blank or not a valid code.
    """
    text = clean_text(value).upper().replace(" ", "")
    if not text:
        return None
    m = _EIRCODE.match(text)
    if m:
        return f"{m[1]} {m[2]}"
    m = _UK_POSTCODE.match(text)
    if m:
        return f"{m[1]} {m[2]}"
    return None


def town_from_postcode(code: str | None) -> str | None:
    """The town an Eircode or postcode belongs to, when its routing key covers only one town.

    "BT35 6PZ" gives Newry. "A91 X2K7" gives None: A91 covers Dundalk and the villages around it.
    """
    if not code:
        return None
    key = code.split(" ")[0]
    towns = [town for town, keys in config.TOWNS.items() if key in keys]
    return towns[0] if len(towns) == 1 else None


def town_matches_postcode(town: str | None, code: str | None) -> bool:
    """False when both are known and the code's routing key does not belong to the town."""
    if not town or not code:
        return True
    return code.split(" ")[0] in config.TOWNS[town]


# ----------------------------------------------------------------------------
# Job types and statuses
# ----------------------------------------------------------------------------

# Checked in order: the first pattern that matches decides the job type.
_JOB_TYPE_PATTERNS = [
    ("Emergency call-out", r"emerg|call[\s-]?out|urgent|no heat|out of hours"),
    (
        "New boiler installation",
        r"new boiler|boiler (install|replace)|install.*boiler|combi|swap old boiler|supply & fit",
    ),
    ("Boiler service", r"service|^bs$|safety check"),
    ("Bathroom & shower fitting", r"bath|shower|en[\s-]?suite|tiling"),
    ("Leak & burst pipe repair", r"leak|burst|pipe|drip|ceiling"),
    ("Radiators & heating controls", r"rad|trv|power ?flush|thermostat|heating control|valve"),
]
_APP_TYPES = {
    "emergency": "Emergency call-out",
    "boiler service": "Boiler service",
    "leak/burst pipe": "Leak & burst pipe repair",
    "boiler install": "New boiler installation",
    "bathroom": "Bathroom & shower fitting",
    "heating & radiators": "Radiators & heating controls",
}


def classify_job_type(*texts) -> str | None:
    """Map free text ("rads bled + TRVs", "BS", "Boiler Install") to one of the six services.

    Several texts can be given (job type, then notes, then invoice description);
    the first one that can be classified wins. Returns None when none can.
    """
    for value in texts:
        text = fold(clean_text(value))
        if not text or text == "other":
            continue
        text = re.sub(r"^cancel+ed\s*-?\s*", "", text)
        if text in _APP_TYPES:
            return _APP_TYPES[text]
        for job_type, pattern in _JOB_TYPE_PATTERNS:
            if re.search(pattern, text):
                return job_type
    return None


def job_status(*texts) -> str:
    """Completed, Cancelled or No access, from a status column or words in the job text and notes."""
    joined = " ".join(fold(clean_text(t)) for t in texts)
    if "cancel" in joined:
        return "Cancelled"
    if "no access" in joined or "no_access" in joined or "no answer" in joined:
        return "No access"
    return "Completed"


def clean_engineer(value, known: list[str]) -> str | None:
    """Match "Declan", "DH" or "declan hanratty" to an engineer's full name."""
    text = fold(clean_text(value))
    if not text:
        return None
    for full in known:
        folded = fold(full)
        initials = "".join(w[0] for w in folded.split(" "))
        if text in (folded, folded.split(" ")[0], initials):
            return full
    return None


# ----------------------------------------------------------------------------
# Invoices and payments
# ----------------------------------------------------------------------------


def clean_invoice_number(value) -> str | None:
    """ "INV-10432", "inv 10432", "10432" -> "INV-10432"."""
    m = re.search(r"(\d{5})", clean_text(value))
    return f"INV-{m[1]}" if m else None


def find_invoice_number(details: str) -> str | None:
    """Pull an invoice number out of a bank description ("TFR J KELLY INV10433")."""
    m = re.search(r"\b(?:INV[\s-]?)?(1\d{4})\b", clean_text(details).upper())
    return f"INV-{m[1]}" if m else None


def clean_job_reference(value) -> str | None:
    """A booking-app job ID in an invoice reference ("TW 2041", "tw-2041") -> "TW-2041"."""
    m = re.search(r"\bTW[\s-]?(\d{4})\b", clean_text(value).upper())
    return f"TW-{m[1]}" if m else None


def invoice_status(value) -> str:
    """Paid, Unpaid or Void, from the accounting tool's status text."""
    text = clean_text(value).lower()
    if text == "paid":
        return "Paid"
    if text in {"void", "voided", "cancelled", "deleted"}:
        return "Void"
    return "Unpaid"


_NON_CUSTOMER = re.compile(r"revenue|interest|transfer from savings|refund|loan|grant", re.IGNORECASE)


def is_non_customer_credit(details: str) -> bool:
    """Bank credits that are not customer payments: tax refunds, interest, own transfers."""
    return bool(_NON_CUSTOMER.search(details or ""))
