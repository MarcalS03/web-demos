"""Checks on the committed CSO files and the generated dashboard data."""

import json

import pandas as pd
import pytest

from pipeline.analyse import pct
from pipeline.clean import SECTOR_COLUMN, build_monthly, build_online_history, read_raw
from pipeline.config import DASHBOARD_DATA, DEFAULT_SECTOR, SECTORS


@pytest.fixture(scope="module")
def raw():
    return read_raw("RSM08"), read_raw("RSM07")


@pytest.fixture(scope="module")
def monthly(raw):
    return build_monthly(*raw)


@pytest.fixture(scope="module")
def dashboard():
    text = DASHBOARD_DATA.read_text(encoding="utf-8")
    return json.loads(text.split("window.DASHBOARD_DATA = ", 1)[1].strip().rstrip(";"))


def test_raw_table_is_complete(raw):
    index, _ = raw
    n_stats = index["STATISTIC"].nunique()
    n_months = index["TLIST(M1)"].nunique()
    n_sectors = index[SECTOR_COLUMN].nunique()
    assert (n_stats, n_sectors) == (8, 22)
    assert len(index) == n_stats * n_months * n_sectors


def test_every_sector_has_a_name(monthly):
    assert set(monthly["sector_code"]) == set(SECTORS)


def test_rebased_twelve_month_changes_match_the_cso(raw, monthly):
    """The CSO publishes its own 12-month % change. Ours, from the rebased index, must agree."""
    index, _ = raw
    cso = index[index["STATISTIC"] == "RSM08C06"].dropna(subset=["VALUE"])
    cso = cso.assign(month=pd.to_datetime(cso["TLIST(M1)"], format="%Y%m"))
    published = index[index["STATISTIC"] == "RSM08C04"]
    published = published.assign(month=pd.to_datetime(published["TLIST(M1)"], format="%Y%m"))
    published = published.set_index([SECTOR_COLUMN, "month"])["VALUE"]
    ours = monthly.set_index(["sector_code", "month"])["volume_sa"]
    compared = 0
    for row in cso.itertuples():
        key = (getattr(row, SECTOR_COLUMN), row.month)
        year_ago = (key[0], row.month - pd.DateOffset(years=1))
        change = pct(ours[key], ours[year_ago])
        # The published index is rounded to 0.1 (so off by up to 0.05) and so is the change.
        now, then = published[key], published[year_ago]
        tolerance = now / then * (0.05 / now + 0.05 / then) * 100 + 0.05
        assert change == pytest.approx(row.VALUE, abs=tolerance), key
        compared += 1
    assert compared > 1000


def test_online_history_starts_before_the_index(raw):
    online = build_online_history(raw[1])
    assert online["month"].min() == pd.Timestamp("2018-12-01")
    assert "X1411" not in set(online["sector_code"])


def test_dashboard_data_matches_a_fresh_calculation(monthly, dashboard):
    """data.js is committed; it must agree with the committed raw data."""
    total = next(s for s in dashboard["sectors"] if s["code"] == DEFAULT_SECTOR)
    rows = monthly[monthly["sector_code"] == DEFAULT_SECTOR].sort_values("month")
    assert dashboard["months"][-1] == rows["month"].max().strftime("%Y-%m")
    assert total["volume_sa"][-1] == pytest.approx(rows["volume_sa"].iloc[-1], abs=0.01)
    assert total["kpi"]["value_vs_base"] == pytest.approx(rows["value_sa"].iloc[-1] - 100,
                                                          abs=0.01)
    assert sum(total["season"]) / 12 == pytest.approx(100, abs=0.1)
    assert len(dashboard["findings"]) == 5
    for sector in dashboard["sectors"]:
        assert len(sector["volume_sa"]) == len(dashboard["months"])
        if sector["online"] is not None:
            assert len(sector["online"]) == len(dashboard["online_months"])
