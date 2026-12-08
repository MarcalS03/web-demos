"""Unit tests: one cleaning rule at a time, on the kinds of values the exports really contain."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from tidewell import rules


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (datetime(2026, 7, 3), date(2026, 7, 3)),
        ("03/07/2026", date(2026, 7, 3)),
        ("3/7/26", date(2026, 7, 3)),
        ("2026-07-03", date(2026, 7, 3)),
        ("2026-09-14T09:30:00", date(2026, 9, 14)),
        ("3 Jul 2026", date(2026, 7, 3)),
        ("3rd July", date(2026, 7, 3)),
        ("21st June", date(2026, 6, 21)),
        ("07 Dec 2026", date(2026, 12, 7)),
        (46206, date(2026, 7, 3)),  # Excel serial number
        ("12/11/2026", date(2026, 11, 12)),  # day first, never month first
    ],
)
def test_parse_date_reads_every_format(raw, expected):
    assert rules.parse_date(raw) == expected


@pytest.mark.parametrize("raw", ["", None, "JULY", "31/02/2026", "next week"])
def test_parse_date_gives_none_when_it_cannot_read_the_value(raw):
    assert rules.parse_date(raw) is None


@pytest.mark.parametrize(
    ("raw", "amount", "currency"),
    [
        ("1234.5", 1234.5, None),
        ("120", 120.0, None),
        ("€1,234.50", 1234.5, "EUR"),
        ("£95.00", 95.0, "GBP"),
        ("1.234,50", 1234.5, None),
        ("405,00", 405.0, None),
        ("EUR 120", 120.0, "EUR"),
        ("€3,215.86", 3215.86, "EUR"),
        (" 37004.41 ", 37004.41, None),
        ("1,234", 1234.0, None),  # three digits after the comma: a thousands separator
        ("-50.00", -50.0, None),
    ],
)
def test_parse_money(raw, amount, currency):
    money = rules.parse_money(raw)
    assert money.amount == pytest.approx(amount)
    assert money.currency == currency


@pytest.mark.parametrize(
    ("raw", "rate"),
    [("13.5%", 0.135), ("13.5", 0.135), ("0.135", 0.135), ("13.5 %", 0.135), ("13.5% incl.", 0.135), ("23%", 0.23)],
)
def test_parse_vat_rate(raw, rate):
    assert rules.parse_vat_rate(raw) == pytest.approx(rate)


def test_reconcile_amounts_fills_in_whatever_is_missing():
    total_only = rules.reconcile_amounts(None, None, 120.0, 0.135)
    assert (total_only.net, total_only.vat, total_only.gross, total_only.rebuilt) == (105.73, 14.27, 120.0, True)
    net_only = rules.reconcile_amounts(92.51, None, None, 0.135)
    assert (net_only.vat, net_only.gross) == (12.49, 105.0)
    complete = rules.reconcile_amounts(105.73, 14.27, 120.0, 0.135)
    assert not complete.rebuilt and not complete.vat_corrected


def test_reconcile_amounts_trusts_the_total_when_vat_does_not_add_up():
    wrong = rules.reconcile_amounts(105.73, 24.27, 120.0, 0.135)
    assert wrong.vat_corrected
    assert (wrong.net, wrong.vat, wrong.gross) == (105.73, 14.27, 120.0)


def test_to_eur_uses_the_months_rate():
    assert rules.to_eur(105.0, "GBP", date(2026, 11, 3)) == 120.75
    assert rules.to_eur(105.0, "EUR", date(2026, 11, 3)) == 105.0


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("MARY MURPHY", "Mary Murphy"),
        ("mary murphy", "Mary Murphy"),
        ("Murphy, Mary", "Mary Murphy"),
        ("Mrs Mary Murphy", "Mary Murphy"),
        ("  Mary  Murphy ", "Mary Murphy"),
        ("SIOBHÁN O'NEILL", "Siobhán O'Neill"),
        ("brendan mcardle", "Brendan McArdle"),
        ("M. Murphy", "M. Murphy"),
        ("HARBOUR LETTINGS LIMITED", "Harbour Lettings Ltd"),
        ("Saltmarsh Cafe and Kitchen", "Saltmarsh Café & Kitchen"),
    ],
)
def test_clean_person_name(raw, clean):
    assert rules.clean_person_name(raw) == clean


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("12 Marsh Ln", "12 Marsh Lane"),
        ("4 Harbour Dr.", "4 Harbour Drive"),
        ("69 Fairgreen Tce", "69 Fairgreen Terrace"),
        ("93 bridge st.", "93 Bridge Street"),
        ("19 radharc na mara", "19 Radharc na Mara"),
        ("83 Rosemount Av.", "83 Rosemount Avenue"),
    ],
)
def test_clean_street(raw, clean):
    assert rules.clean_street(raw) == clean


@pytest.mark.parametrize(
    ("raw", "town"),
    [
        ("DUNDALK", "Dundalk"),
        ("Dundalk, Co. Louth", "Dundalk"),
        ("Dundalk Co Louth", "Dundalk"),
        ("Dundlak", "Dundalk"),
        ("Blackrock, Dundalk", "Blackrock"),
        ("Castle Bellingham", "Castlebellingham"),
        ("Newry, Co. Down", "Newry"),
        ("Newry BT35", "Newry"),
        ("", None),
        ("Cork", None),
    ],
)
def test_clean_town(raw, town):
    assert rules.clean_town(raw) == town


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        ("a91 x2k7", "A91 X2K7"),
        ("A91X2K7", "A91 X2K7"),
        ("A91 X2K7", "A91 X2K7"),
        ("bt356pz", "BT35 6PZ"),
        ("", None),
        ("12345", None),
    ],
)
def test_clean_eircode(raw, code):
    assert rules.clean_eircode(raw) == code


def test_town_from_postcode_only_when_the_area_is_one_town():
    assert rules.town_from_postcode("BT35 6PZ") == "Newry"
    assert rules.town_from_postcode("A91 X2K7") is None  # Dundalk and the villages around it


@pytest.mark.parametrize(
    ("texts", "job_type"),
    [
        (("BS",), "Boiler service"),
        (("service - oil boiler",), "Boiler service"),
        (("rads bled + TRVs",), "Radiators & heating controls"),
        (("new combi fitted",), "New boiler installation"),
        (("burst pipe attic",), "Leak & burst pipe repair"),
        (("CANCELLED - EMERGENCY",), "Emergency call-out"),
        (("Boiler Install",), "New boiler installation"),
        (("Heating & Radiators",), "Radiators & heating controls"),
        (("Other", "replace shower valve"), "Bathroom & shower fitting"),
        (("Other", "water coming through ceiling"), "Leak & burst pipe repair"),
        (("Supply & fit new boiler",), "New boiler installation"),
        (("Out of hours call-out",), "Emergency call-out"),
    ],
)
def test_classify_job_type(texts, job_type):
    assert rules.classify_job_type(*texts) == job_type


@pytest.mark.parametrize("texts", [("Other", "see email"), ("", ""), ("Other", "job type?")])
def test_classify_job_type_gives_none_when_the_text_says_nothing(texts):
    assert rules.classify_job_type(*texts) is None


@pytest.mark.parametrize(
    ("texts", "status"),
    [
        (("CANCELLED - boiler service", "cust cancelled"), "Cancelled"),
        (("leak repair", "no answer at door"), "No access"),
        (("leak repair", "NO ACCESS - rebook"), "No access"),
        (("boiler service", "dog in garden"), "Completed"),
    ],
)
def test_job_status(texts, status):
    assert rules.job_status(*texts) == status


@pytest.mark.parametrize(
    ("details", "number"),
    [
        ("CARD PAYMENT INV-10432", "INV-10432"),
        ("TFR J KELLY INV10433", "INV-10433"),
        ("MURPHY 10434", "INV-10434"),
        ("SEPA CREDIT M MACKIN REF INV 10041", "INV-10041"),
        ("TFR J KELLY", None),
        ("TRANSFER FROM SAVINGS 4471", None),
    ],
)
def test_find_invoice_number(details, number):
    assert rules.find_invoice_number(details) == number


@pytest.mark.parametrize(
    ("raw", "ref"), [("TW-2041", "TW-2041"), ("TW 2041", "TW-2041"), ("tw-2041", "TW-2041"), ("Murphy boiler", None)]
)
def test_clean_job_reference(raw, ref):
    assert rules.clean_job_reference(raw) == ref


@pytest.mark.parametrize(
    ("raw", "status"),
    [
        ("Paid", "Paid"),
        ("PAID", "Paid"),
        ("paid ", "Paid"),
        ("Void", "Void"),
        ("Awaiting payment", "Unpaid"),
        ("Overdue", "Unpaid"),
        ("Sent", "Unpaid"),
    ],
)
def test_invoice_status(raw, status):
    assert rules.invoice_status(raw) == status


def test_non_customer_credits_are_recognised():
    assert rules.is_non_customer_credit("REVENUE COMMISSIONERS REFUND")
    assert rules.is_non_customer_credit("TRANSFER FROM SAVINGS 4471")
    assert not rules.is_non_customer_credit("TFR J KELLY INV10433")
