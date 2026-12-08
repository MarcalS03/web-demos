"""Tests for the cleaning step: the clean table must equal the generator's ground truth."""

import pandas as pd
import pytest

from clean import NEW_COLUMNS, OLD_COLUMNS, clean_exports, normalise_name, parse_money
from generate import generate_sales

TRUTH_COLUMNS = ["receipt", "timestamp", "item", "qty", "unit_price", "line_total", "payment", "till"]


def test_generator_is_deterministic(truth):
    again = generate_sales()
    pd.testing.assert_frame_equal(truth, again)


def test_clean_matches_ground_truth_row_for_row(truth, cleaned):
    clean, _ = cleaned
    expected = truth.sort_values(["timestamp", "receipt", "item"], kind="stable").reset_index(drop=True)
    pd.testing.assert_frame_equal(clean[TRUTH_COLUMNS], expected[TRUTH_COLUMNS], check_dtype=False)


def test_clean_total_matches_ground_truth(truth, cleaned):
    clean, _ = cleaned
    assert clean["line_total"].sum() == pytest.approx(truth["line_total"].sum(), abs=0.01)


def test_log_counts_match_the_injected_mess(raw_files, cleaned):
    _, log = cleaned
    counts = log.counts
    rows = [row for f in raw_files.values() for row in f[1:]]
    assert counts["Raw rows read"] == len(rows)
    assert counts["Blank rows removed"] == sum(1 for r in rows if not any(c.strip() for c in r))
    assert counts["TOTAL footer rows removed"] == 6  # one per old-till file
    assert counts["Till test lines removed"] == 3
    # Rows lost: blanks, footers, test lines and duplicates, nothing else.
    lost = (counts["Blank rows removed"] + counts["TOTAL footer rows removed"]
            + counts["Till test lines removed"]
            + counts["Duplicate rows removed (overlapping exports and till sync glitches)"])
    assert counts["Raw rows read"] - lost == counts["Clean rows"]


def test_overlapping_exports_are_deduplicated(cleaned):
    clean, _ = cleaned
    feb_28 = clean[clean["timestamp"].dt.date == pd.Timestamp("2025-02-28").date()]
    assert set(feb_28["source_file"]) == {"saltmarsh-till-2025-02.csv"}
    sep_30 = clean[clean["timestamp"].dt.date == pd.Timestamp("2025-09-30").date()]
    assert set(sep_30["source_file"]) == {"saltmarsh-till-2025-09.csv"}


def test_every_item_is_on_the_menu_and_totals_reconcile(cleaned):
    clean, _ = cleaned
    assert clean["category"].notna().all()
    assert ((clean["qty"] * clean["unit_price"] - clean["line_total"]).abs() < 0.005).all()
    assert (clean.loc[clean["is_refund"], "line_total"] < 0).all()


# ---------------------------------------------------------------------------
# Small hand-written exports for each rule
# ---------------------------------------------------------------------------

def old_file(*rows):
    return [list(OLD_COLUMNS)] + [list(r) for r in rows]


def new_file(*rows):
    return [list(NEW_COLUMNS)] + [list(r) for r in rows]


def test_old_till_dates_are_day_first():
    clean, _ = clean_exports({"a.csv": old_file(["1", "03/04/2025", "09:15", "FLAT WHITE", "2", "€3.70", "€7.40", "Card"])})
    assert clean.loc[0, "timestamp"] == pd.Timestamp("2025-04-03 09:15")
    assert clean.loc[0, "item"] == "Flat White"
    assert clean.loc[0, "line_total"] == pytest.approx(7.40)


def test_resaved_new_till_dates_are_detected():
    clean, log = clean_exports({"a.csv": new_file(["SM-1", "05-Sep-25", "12:01:09", "Soup of the Day", "1", "7", "7", "Card"])})
    assert clean.loc[0, "timestamp"] == pd.Timestamp("2025-09-05 12:01:09")
    assert log.counts["Dates in DD-Mon-YY format (file re-saved in Excel) converted"] == 1


def test_a_file_mixing_date_formats_is_rejected():
    with pytest.raises(ValueError, match="date format"):
        clean_exports({"a.csv": new_file(["SM-1", "2025-09-05", "12:01:09", "Latte", "1", "3.9", "3.9", "Card"],
                                         ["SM-2", "06-Sep-25", "12:02:09", "Latte", "1", "3.9", "3.9", "Card"])})


def test_refund_prefix_and_negative_quantity():
    clean, _ = clean_exports({"a.csv": new_file(
        ["SM-1", "2025-08-01", "10:00:00", "Latte", "1", "3.9", "3.9", "Card"],
        ["SM-2", "2025-08-01", "10:20:00", "Refund - latte", "-1", "3.9", "-3.9", "Card"])})
    assert list(clean["item"]) == ["Latte", "Latte"]
    assert list(clean["is_refund"]) == [False, True]
    assert clean["line_total"].sum() == pytest.approx(0)


def test_blank_footer_test_and_duplicate_rows_are_dropped():
    sale = ["SM-5", "2025-07-01", "09:00:00", "Americano", "1", "3.3", "3.3", "Card"]
    clean, log = clean_exports({"a.csv": new_file(
        ["SM-0", "2025-07-01", "07:40:00", "TEST ITEM", "1", "0.01", "0.01", "Card"],
        sale, list(sale), [""] * 8)})
    assert len(clean) == 1
    assert log.counts["Duplicate rows removed (overlapping exports and till sync glitches)"] == 1
    assert log.counts["Blank rows removed"] == 1
    assert log.counts["Till test lines removed"] == 1


def test_unknown_product_stops_the_build():
    with pytest.raises(ValueError, match="unknown product"):
        clean_exports({"a.csv": new_file(["SM-1", "2025-08-01", "10:00:00", "Mystery Muffin", "1", "3", "3", "Card"])})


def test_line_total_mismatch_stops_the_build():
    with pytest.raises(ValueError, match="does not equal"):
        clean_exports({"a.csv": new_file(["SM-1", "2025-08-01", "10:00:00", "Latte", "2", "3.9", "3.9", "Card"])})


def test_unknown_layout_is_rejected():
    with pytest.raises(ValueError, match="layout"):
        clean_exports({"a.csv": [["Date", "Item", "Amount"], ["2025-01-01", "Latte", "3.9"]]})


@pytest.mark.parametrize("variant", ["Smoked Mackerel Pate", "smoked  mackerel pâté", " SMOKED MACKEREL PÂTÉ ",
                                     "MACKEREL PATE"])
def test_name_variants_normalise_to_one_key(variant):
    from clean import NAME_LOOKUP
    assert NAME_LOOKUP[normalise_name(variant)] == "Smoked Mackerel Pâté"


def test_and_and_ampersand_match():
    assert normalise_name("Fruit Scone, Jam and Cream") == normalise_name("Fruit Scone, Jam & Cream")


@pytest.mark.parametrize("text, value", [("€3.70", 3.70), ("-€4.00", -4.0), ("3.7", 3.7), (" 12 ", 12.0),
                                         ("€1,250.00", 1250.0)])
def test_parse_money(text, value):
    assert parse_money(text) == pytest.approx(value)


def test_row_issues_match_the_counts(cleaned):
    _, log = cleaned
    flagged = {}
    for issues in log.row_issues.values():
        for issue in issues:
            flagged[issue] = flagged.get(issue, 0) + 1
    assert flagged["Blank row"] == log.counts["Blank rows removed"]
    assert flagged["Duplicate row"] == log.counts["Duplicate rows removed (overlapping exports and till sync glitches)"]
    assert flagged["Refund"] == log.counts["Refund lines kept as negative sales"]
    assert flagged["Product name fixed"] == log.counts["Misspelt or inconsistently typed product names fixed"]
