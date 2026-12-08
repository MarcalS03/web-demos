import pandas as pd
import pytest

from pipeline.analyse import (annual_change, full_years, online_summary, pct, seasonality,
                              since_base, year_to_date)
from tests.helpers import sector_frame

PATTERN = [80, 90, 95, 100, 100, 105, 95, 95, 95, 95, 110, 140]  # averages exactly 100


def test_pct():
    assert pct(110, 100) == pytest.approx(10)
    assert pct(90, 100) == pytest.approx(-10)


def test_seasonality_recovers_the_pattern_despite_growth():
    # Three years with the same seasonal pattern and 10% growth a year.
    values = [level * factor / 100 for level in (100, 110, 121) for factor in PATTERN]
    frame = sector_frame({"volume_raw": values}, "2022-01-01")
    season = seasonality(frame, [2022, 2023, 2024])
    assert season == pytest.approx(PATTERN)
    assert sum(season) / 12 == pytest.approx(100)


def test_seasonality_ignores_years_not_asked_for():
    noisy_2021 = [500.0] * 12
    values = noisy_2021 + [factor * 1.0 for factor in PATTERN]
    frame = sector_frame({"volume_raw": values}, "2021-01-01")
    assert seasonality(frame, [2022]) == pytest.approx(PATTERN)


def test_full_years_skips_partial_years_and_years_before_the_base():
    frame = sector_frame({"volume_raw": [1.0] * 34}, "2021-01-01")  # to Oct 2023
    assert full_years(frame, since=2022) == [2022]


def test_since_base_and_price_effect():
    frame = sector_frame({"value_sa": [100.0, 121.0], "volume_sa": [100.0, 110.0]}, "2026-09-01")
    result = since_base(frame)
    assert result["value"] == pytest.approx(21)
    assert result["volume"] == pytest.approx(10)
    # 121 / 110: the same goods cost 10% more.
    assert result["price_effect"] == pytest.approx(10)


def test_year_to_date_compares_the_same_months():
    # 2025: Jan-Dec at 100. 2026: Jan-Mar at 105. December 2025 must not count.
    values = [100.0] * 11 + [300.0] + [105.0] * 3
    frame = sector_frame({"volume_raw": values, "value_raw": values}, "2025-01-01")
    result = year_to_date(frame)
    assert result["year"] == 2026 and result["through_month"] == 3
    assert result["volume"] == pytest.approx(5)


def test_annual_change_uses_whole_year_averages():
    values = [100.0] * 12 + [90.0] * 6 + [120.0] * 6
    frame = sector_frame({"volume_raw": values}, "2022-01-01")
    assert annual_change(frame, 2022, 2023) == pytest.approx(5)


def test_online_summary():
    frame = sector_frame({"online_share": [4.0] * 12 + [20.0, 9.0, 8.0]}, "2019-01-01")
    result = online_summary(frame)
    assert result == {"latest": 8.0, "latest_month": "2020-03", "avg_2019": 4.0,
                      "peak": 20.0, "peak_month": "2020-01"}


def test_online_summary_is_none_when_never_published():
    frame = sector_frame({"online_share": [None, None]}, "2019-01-01")
    assert online_summary(frame) is None
