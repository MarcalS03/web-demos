"""Customer matching: merge spellings of the same customer, never merge different people."""

from __future__ import annotations

import pandas as pd

from tidewell.customers import best_name, match_customers, names_compatible


def test_names_compatible_allows_typos_initials_and_accents():
    assert names_compatible("Michael Moorre", "Michael Moore")
    assert names_compatible("M. Hughes", "Mark Hughes")
    assert names_compatible("Siobhan Byrne", "Siobhán Byrne")
    assert names_compatible("Niamh O'Briien", "Niamh O'Brien")
    assert names_compatible("Brendan Wlash", "Brendan Walsh")


def test_names_compatible_keeps_different_people_apart():
    assert not names_compatible("Mary Murphy", "John Murphy")
    assert not names_compatible("Mary Murphy", "Mary Kelly")
    assert not names_compatible("M. Murphy", "J. Murphy")


def _jobs(rows):
    return pd.DataFrame(rows, columns=["customer", "street", "town", "eircode"])


def test_same_person_same_address_is_one_customer():
    ids = match_customers(
        _jobs(
            [
                ["Michael Moore", "81 Hill Street", "Dundalk", "A91 H2C5"],
                ["Michael Moorre", "81 Hill Street", None, None],
                ["M. Moore", "81 Hil Street", "Dundalk", None],
            ]
        )
    )
    assert ids.nunique() == 1


def test_same_name_different_address_is_two_customers():
    ids = match_customers(
        _jobs(
            [
                ["Mary Murphy", "12 Marsh Lane", "Dundalk", None],
                ["Mary Murphy", "40 Church Street", "Drogheda", None],
            ]
        )
    )
    assert ids.nunique() == 2


def test_same_house_number_and_street_in_different_towns_is_two_customers():
    ids = match_customers(
        _jobs(
            [
                ["Mary Murphy", "12 Church Street", "Dundalk", None],
                ["Mary Murphy", "12 Church Street", "Ardee", None],
            ]
        )
    )
    assert ids.nunique() == 2


def test_shared_eircode_links_records_with_different_street_spellings():
    ids = match_customers(
        _jobs(
            [
                ["Aoife Duffy", "118 Willow Crescent", "Carlingford", "A91 VKP7"],
                ["Aoife Duffy", "Willow Cres", None, "A91 VKP7"],
            ]
        )
    )
    assert ids.nunique() == 1


def test_a_business_is_one_customer_at_every_property():
    ids = match_customers(
        _jobs(
            [
                ["Harbour Lettings Ltd", "65 Cois Abhann", "Dundalk", None],
                ["Harbour Lettings Ltd", "3 Strand Road", "Blackrock", None],
                ["Harbour Lettings Ltd", "10 Mill Road", "Ardee", "A92 1234"],
            ]
        )
    )
    assert ids.nunique() == 1


def test_best_name_prefers_full_repeated_accented_spelling():
    assert best_name(["M. Murphy", "Mary Murphy", "Mary Murphy", "Mary Murhpy"]) == "Mary Murphy"
    assert best_name(["Siobhán Byrne", "Siobhan Byrne"]) == "Siobhán Byrne"
