"""Tests for the summary tables: every table must reconcile to the same totals."""

import pytest

from analysis import mess_impact, summarise


@pytest.fixture(scope="module")
def summary(cleaned):
    clean, _ = cleaned
    return summarise(clean)


def test_kpis(summary, cleaned):
    clean, _ = cleaned
    k = summary.kpis
    assert k["net_sales"] == pytest.approx(clean["line_total"].sum(), abs=0.01)
    assert k["net_sales"] == pytest.approx(k["gross_sales"] - k["refunds"], abs=0.01)
    assert k["orders"] == clean.loc[~clean["is_refund"], "receipt"].nunique()
    assert k["aov"] == pytest.approx(k["gross_sales"] / k["orders"], abs=0.01)
    assert k["trading_days"] == 361  # 365 days minus 4 closed days


@pytest.mark.parametrize("table", ["monthly", "weekday", "categories", "dayparts"])
def test_net_sales_reconcile(summary, table):
    assert getattr(summary, table)["net_sales"].sum() == pytest.approx(summary.kpis["net_sales"], abs=0.01)


def test_shares_add_to_one(summary):
    for table in ("weekday", "categories", "dayparts", "products"):
        assert getattr(summary, table)["share_of_sales"].sum() == pytest.approx(1.0)
    assert summary.hourly["share_of_orders"].sum() == pytest.approx(1.0)


def test_products_reconcile(summary):
    p = summary.products
    assert p["net_sales"].sum() == pytest.approx(summary.kpis["net_sales"], abs=0.01)
    assert p["qty"].sum() == summary.kpis["items_sold"]
    assert list(p.index) == list(range(1, len(p) + 1))
    assert p["net_sales"].is_monotonic_decreasing


def test_orders_reconcile(summary):
    orders = summary.kpis["orders"]
    assert summary.monthly["orders"].sum() == orders
    assert summary.weekday["orders"].sum() == orders
    assert summary.hourly["orders"].sum() == orders
    assert summary.dayparts["orders"].sum() == orders
    assert summary.payments["orders"].sum() == orders


def test_heatmap_scales_back_to_order_count(summary):
    days = summary.weekday.set_index("weekday_name")["trading_days"]
    total = (summary.heatmap.mul(days, axis=0)).sum().sum()
    assert total == pytest.approx(summary.kpis["orders"])


def test_month_on_month(summary):
    m = summary.monthly
    expected = m.loc[8, "net_sales"] / m.loc[7, "net_sales"] - 1
    assert m.loc[8, "mom_change"] == pytest.approx(expected)


def test_supper_only_on_thursday_to_saturday(cleaned):
    clean, _ = cleaned
    supper = clean[clean["timestamp"].dt.hour >= 18]
    assert set(supper["timestamp"].dt.day_of_week) == {3, 4, 5}


def test_mess_impact_is_duplicates_and_test_lines(raw_files, cleaned):
    clean, _ = cleaned
    impact = mess_impact(raw_files, clean)
    assert impact["overstated_by"] > 0
    assert impact["naive_total"] == pytest.approx(impact["clean_total"] + impact["overstated_by"])
