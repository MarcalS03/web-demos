import pandas as pd
import pytest

from pipeline.clean import build_monthly, check_monthly, rebase, tidy_index, tidy_online
from tests.helpers import index_raw, online_raw

START = "2021-01-01"
N = 36  # Jan 2021 to Dec 2023


def flat(level: float) -> list[float]:
    return [level] * N


def test_tidy_index_keeps_codes_as_text_and_drops_percent_changes():
    raw = index_raw({"45": {"volume_raw": flat(50.0)}}, START)
    tidy = tidy_index(raw)
    assert tidy["sector_code"].unique().tolist() == ["45"]
    assert list(tidy.columns) == ["sector_code", "month", "value_raw", "volume_raw",
                                  "value_sa", "volume_sa"]
    assert len(tidy) == N


def test_tidy_index_rejects_duplicate_rows():
    raw = index_raw({"45": {"volume_raw": flat(50.0)}}, START)
    with pytest.raises(ValueError, match="more than one value"):
        tidy_index(pd.concat([raw, raw.iloc[[0]]]))


def test_rebase_makes_base_year_average_100_and_keeps_changes():
    values = [80.0 + i for i in range(N)]  # 2022 is months 12..23, average 97.5
    frame = pd.DataFrame({"sector_code": "A",
                          "month": pd.date_range(START, periods=N, freq="MS"),
                          "volume_raw": values})
    out = rebase(frame, ["volume_raw"], base_year=2022)
    assert out.loc[out["month"].dt.year == 2022, "volume_raw"].mean() == pytest.approx(100)
    assert out["volume_raw"].iloc[0] == pytest.approx(80 / 97.5 * 100)
    # Rebasing must never change a growth rate.
    before = values[30] / values[18]
    after = out["volume_raw"].iloc[30] / out["volume_raw"].iloc[18]
    assert after == pytest.approx(before)


def test_rebase_needs_a_complete_base_year():
    frame = pd.DataFrame({"sector_code": "A",
                          "month": pd.date_range("2022-02-01", periods=11, freq="MS"),
                          "volume_raw": 1.0})
    with pytest.raises(ValueError, match="all 12 months"):
        rebase(frame, ["volume_raw"], base_year=2022)


def test_tidy_online_drops_online_only_retailers():
    raw = online_raw({"X1320": [5.0, 6.0], "X1411": [90.0, 91.0]}, START)
    assert tidy_online(raw)["sector_code"].unique().tolist() == ["X1320"]


def test_build_monthly_joins_online_share_and_names_sectors():
    raw = index_raw({"X1320": {"volume_raw": flat(110.0)},
                     "5630": {"volume_raw": flat(150.0)}}, START)
    online = online_raw({"X1320": [7.5] * N, "5630": [None] * N}, START)
    monthly = build_monthly(raw, online)
    assert set(monthly["sector"]) == {"All retail (excl. motor trades)", "Pubs and bars"}
    assert monthly.loc[monthly["sector_code"] == "X1320", "online_share"].eq(7.5).all()
    assert monthly.loc[monthly["sector_code"] == "5630", "online_share"].isna().all()
    # Flat series become exactly 100 once rebased.
    assert monthly["volume_sa"].round(9).eq(100).all()


def test_build_monthly_rejects_an_unknown_sector():
    raw = index_raw({"Z9999": {"volume_raw": flat(100.0)}}, START)
    with pytest.raises(ValueError, match="no plain-English name"):
        build_monthly(raw, online_raw({}, START))


def _good_monthly() -> pd.DataFrame:
    raw = index_raw({"X1320": {"volume_raw": flat(100.0)}}, START)
    return build_monthly(raw, online_raw({"X1320": [5.0] * N}, START))


def test_check_monthly_catches_a_gap():
    monthly = _good_monthly().drop(index=5)
    with pytest.raises(ValueError, match="gap"):
        check_monthly(monthly)


def test_check_monthly_catches_an_impossible_online_share():
    monthly = _good_monthly()
    monthly.loc[3, "online_share"] = 140.0
    with pytest.raises(ValueError, match="0-100%"):
        check_monthly(monthly)


def test_check_monthly_catches_a_missing_value():
    monthly = _good_monthly()
    monthly.loc[3, "value_sa"] = None
    with pytest.raises(ValueError, match="missing"):
        check_monthly(monthly)
