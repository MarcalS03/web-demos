"""Clean the Saltmarsh till exports into one tidy table of sales lines.

The rules are explicit rather than clever: each source file is read with the
layout and date format of the till that produced it, product names are matched to
the menu through a normalised lookup, and anything the rules do not recognise stops
the build instead of being guessed. Every fix is counted in a cleaning log.
"""

from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from menu import BY_NAME, PRODUCTS

# Column layouts of the two tills, mapped to one schema.
OLD_COLUMNS = {"Receipt No": "receipt", "Date": "date", "Time": "time", "Item": "item",
               "Qty": "qty", "Unit Price": "unit_price", "Line Total": "line_total",
               "Payment": "payment"}
NEW_COLUMNS = {"receipt_id": "receipt", "date": "date", "time": "time", "product": "item",
               "quantity": "qty", "price": "unit_price", "amount": "line_total",
               "tender": "payment"}

# Date formats seen in the exports. Each file is parsed with one known format, never guessed:
# "03/04/2025" means 3 April here, and a guessing parser would happily read it as 4 March.
DATE_FORMATS = {"old": "%d/%m/%Y", "new": "%Y-%m-%d", "resaved": "%d-%b-%y"}

REFUND_PREFIX = re.compile(r"^\s*refund\s*-\s*", re.IGNORECASE)
TEST_ITEM = re.compile(r"^\s*test\b", re.IGNORECASE)

OUTPUT_COLUMNS = ["receipt", "timestamp", "item", "category", "qty", "unit_price", "line_total",
                  "payment", "till", "is_refund", "source_file"]


def normalise_name(text: str) -> str:
    """Reduce a product name to a matching key: no accents, case, punctuation or extra spaces."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def _build_lookup() -> dict[str, str]:
    lookup: dict[str, str] = {}
    for p in PRODUCTS:
        for alias in (p.name, p.old_till_label):
            key = normalise_name(alias)
            if lookup.get(key, p.name) != p.name:
                raise ValueError(f"Alias {alias!r} matches two products")
            lookup[key] = p.name
    return lookup


NAME_LOOKUP = _build_lookup()


def parse_money(text: str) -> float:
    """Parse '€3.70', '-€4.00', '3.7' or ' 12 ' into a float."""
    cleaned = text.replace("€", "").replace(",", "").strip()
    if not cleaned:
        raise ValueError("empty amount")
    return float(cleaned)


@dataclass
class CleaningLog:
    """Counts of every fix, in the order they are applied, and the problems found on each raw row.

    ``row_issues`` maps (file name, line number in that file) to short labels such as
    "Duplicate row", so the raw data sheet can show exactly what was wrong with each line.
    """
    counts: dict[str, int] = field(default_factory=dict)
    row_issues: dict[tuple[str, int], list[str]] = field(default_factory=dict)

    def add(self, step: str, n: int) -> None:
        self.counts[step] = self.counts.get(step, 0) + int(n)

    def flag(self, rows: pd.DataFrame, issue: str) -> None:
        for key in zip(rows["source_file"], rows["raw_line"]):
            self.row_issues.setdefault(key, []).append(issue)

    def record(self, step: str, rows: pd.DataFrame, issue: str | None = None) -> None:
        """Count a fix and, when it is a problem worth showing, flag the rows it touched."""
        self.add(step, len(rows))
        if issue:
            self.flag(rows, issue)

    def as_rows(self) -> list[tuple[str, int]]:
        return list(self.counts.items())


def detect_layout(header: list[str]) -> str:
    if header == list(OLD_COLUMNS):
        return "old"
    if header == list(NEW_COLUMNS):
        return "new"
    raise ValueError(f"Unknown export layout: {header}")


def read_export(path: Path) -> list[list[str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.reader(fh))


def detect_date_format(layout: str, dates: pd.Series) -> str:
    """Pick the one date format that parses every date in a file, and insist there is exactly one."""
    candidates = ["old"] if layout == "old" else ["new", "resaved"]
    fits = [name for name in candidates
            if pd.to_datetime(dates, format=DATE_FORMATS[name], errors="coerce").notna().all()]
    if len(fits) != 1:
        raise ValueError(f"Could not settle on one date format for {layout} till file: {fits}")
    return fits[0]


def clean_exports(files: dict[str, list[list[str]]]) -> tuple[pd.DataFrame, CleaningLog]:
    """Clean raw exports given as {file name: rows including the header row}."""
    log = CleaningLog()
    frames = []
    for name in sorted(files):
        rows = files[name]
        layout = detect_layout(rows[0])
        columns = OLD_COLUMNS if layout == "old" else NEW_COLUMNS
        df = pd.DataFrame(rows[1:], columns=list(columns.values()), dtype=str)
        df["source_file"] = name
        df["raw_line"] = range(2, len(df) + 2)  # line 1 is the header
        log.add("Raw rows read", len(df))

        blank = df[list(columns.values())].apply(lambda col: col.str.strip() == "").all(axis=1)
        log.record("Blank rows removed", df[blank], "Blank row")
        df = df[~blank]

        footer = df["receipt"].str.strip().str.upper() == "TOTAL"
        log.record("TOTAL footer rows removed", df[footer], "TOTAL footer")
        df = df[~footer]

        test = df["item"].str.match(TEST_ITEM)
        log.record("Till test lines removed", df[test], "Till test line")
        df = df[~test].copy()

        date_format = detect_date_format(layout, df["date"])
        if date_format == "resaved":
            log.record("Dates in DD-Mon-YY format (file re-saved in Excel) converted", df, "Re-saved date")
        elif date_format == "old":
            log.record("Dates in DD/MM/YYYY format (old till) converted", df)
        time_format = " %H:%M" if layout == "old" else " %H:%M:%S"
        df["timestamp"] = pd.to_datetime(df["date"].str.strip() + " " + df["time"].str.strip(),
                                         format=DATE_FORMATS[date_format] + time_format)

        euro = df["unit_price"].str.contains("€") | df["line_total"].str.contains("€")
        log.record("Amounts stored as text with a € sign converted to numbers", df[euro])
        df["qty"] = df["qty"].str.strip().astype(int)
        df["unit_price"] = df["unit_price"].map(parse_money)
        df["line_total"] = df["line_total"].map(parse_money)

        refund_named = df["item"].str.match(REFUND_PREFIX)
        df["item"] = df["item"].str.replace(REFUND_PREFIX, "", regex=True)
        canonical = df["item"].map(normalise_name).map(NAME_LOOKUP)
        unknown = sorted(df.loc[canonical.isna(), "item"].unique())
        if unknown:
            raise ValueError(f"{name}: unknown product names {unknown}")
        # A name is irregular when it is neither a menu name nor an old till button label as printed.
        regular = df["item"].isin(BY_NAME) | df["item"].isin({p.old_till_label for p in PRODUCTS})
        log.record("Misspelt or inconsistently typed product names fixed", df[~regular], "Product name fixed")
        if layout == "old":
            log.record("Old till button labels mapped to full menu names", df)
        df["item"] = canonical

        payment = df["payment"].str.strip().str.title()
        changed = payment != df["payment"]
        log.record("Payment labels standardised (CARD to Card)", df[changed], "Payment label fixed")
        df["payment"] = payment
        if not df["payment"].isin(["Card", "Cash"]).all():
            raise ValueError(f"{name}: unknown payment types {sorted(df['payment'].unique())}")

        df["is_refund"] = df["qty"] < 0
        if (refund_named & ~df["is_refund"]).any():
            raise ValueError(f"{name}: a 'Refund -' line has a positive quantity")
        df["till"] = layout
        frames.append(df)

    data = pd.concat(frames, ignore_index=True)
    # The till prints one line per product per receipt, so a second identical line is a duplicate.
    dupes = data.duplicated(subset=["receipt", "timestamp", "item", "qty", "unit_price", "line_total", "payment"])
    log.record("Duplicate rows removed (overlapping exports and till sync glitches)", data[dupes], "Duplicate row")
    data = data[~dupes].copy()

    data["category"] = data["item"].map(lambda i: BY_NAME[i].category)
    mismatch = (data["qty"] * data["unit_price"] - data["line_total"]).abs() > 0.005
    if mismatch.any():
        raise ValueError(f"{mismatch.sum()} lines where qty x price does not equal the line total")
    log.record("Refund lines kept as negative sales", data[data["is_refund"]], "Refund")

    data["receipt"] = data["receipt"].str.strip()
    data = data.sort_values(["timestamp", "receipt", "item"], kind="stable").reset_index(drop=True)
    log.add("Clean rows", len(data))
    return data[OUTPUT_COLUMNS], log


def clean_directory(raw_dir: Path) -> tuple[pd.DataFrame, CleaningLog]:
    files = {p.name: read_export(p) for p in sorted(raw_dir.glob("saltmarsh-till-*.csv"))}
    if not files:
        raise FileNotFoundError(f"No till exports in {raw_dir}")
    return clean_exports(files)
