"""Turn the two raw CSO tables into one tidy monthly table.

Output: one row per sector and month, with
  sector_code, sector, kind, month,
  value_raw, volume_raw, value_sa, volume_sa   (indexes rebased so the 2022 average = 100)
  online_share                                 (% of turnover from online sales, may be blank)

"value" is what goes through the till in euro; "volume" strips out price changes, so it tracks
the amount of goods actually sold. "_sa" means seasonally adjusted by the CSO; "_raw" is unadjusted.
"""

import pandas as pd

from .config import BASE_YEAR, ONLINE_ONLY_CODES, RAW_DIR, SECTORS, STATISTICS

INDEX_COLUMNS = list(STATISTICS.values())
SECTOR_COLUMN = "C02583V03135"  # the CSO's dimension id for "NACE Group"


def read_raw(code: str) -> pd.DataFrame:
    """Read one gzipped CSO CSV, keeping codes as text (e.g. "45" must not become 45)."""
    return pd.read_csv(
        RAW_DIR / f"{code}.csv.gz",
        encoding="utf-8-sig",
        dtype={"STATISTIC": str, "TLIST(M1)": str, SECTOR_COLUMN: str},
    )


def _month(column: pd.Series) -> pd.Series:
    return pd.to_datetime(column, format="%Y%m")


def tidy_index(raw: pd.DataFrame) -> pd.DataFrame:
    """RSM08 long format -> one row per sector and month with the four index columns."""
    kept = raw[raw["STATISTIC"].isin(STATISTICS)].copy()
    kept["measure"] = kept["STATISTIC"].map(STATISTICS)
    kept["month"] = _month(kept["TLIST(M1)"])
    kept = kept.rename(columns={SECTOR_COLUMN: "sector_code"})
    if kept.duplicated(["sector_code", "month", "measure"]).any():
        raise ValueError("RSM08 has more than one value for a sector, month and measure")
    wide = kept.pivot(index=["sector_code", "month"], columns="measure", values="VALUE")
    return wide.reindex(columns=INDEX_COLUMNS).reset_index()


def tidy_online(raw: pd.DataFrame) -> pd.DataFrame:
    """RSM07 long format -> sector_code, month, online_share."""
    online = raw.rename(columns={SECTOR_COLUMN: "sector_code", "VALUE": "online_share"})
    online = online[~online["sector_code"].isin(ONLINE_ONLY_CODES)].copy()
    online["month"] = _month(online["TLIST(M1)"])
    if online.duplicated(["sector_code", "month"]).any():
        raise ValueError("RSM07 has more than one value for a sector and month")
    return online[["sector_code", "month", "online_share"]]


def rebase(frame: pd.DataFrame, columns: list[str], base_year: int = BASE_YEAR) -> pd.DataFrame:
    """Rescale each sector's index columns so their average over base_year is exactly 100.

    Rebasing is a straight division, so it changes the scale of a series but never its shape:
    every percentage change between two months is the same before and after.
    """
    out = frame.copy()
    in_base = out["month"].dt.year == base_year
    months_in_base = out[in_base].groupby("sector_code")["month"].nunique()
    if not (months_in_base == 12).all() or set(months_in_base.index) != set(out["sector_code"]):
        raise ValueError(f"every sector needs all 12 months of {base_year} to rebase")
    base = out[in_base].groupby("sector_code")[columns].mean()
    for column in columns:
        out[column] = out[column] / out["sector_code"].map(base[column]) * 100
    return out


def build_monthly(index_raw: pd.DataFrame, online_raw: pd.DataFrame) -> pd.DataFrame:
    """Tidy, join and rebase the two tables, then check the result."""
    index = tidy_index(index_raw)
    unknown = set(index["sector_code"]) - set(SECTORS)
    if unknown:
        raise ValueError(f"RSM08 has sectors with no plain-English name: {sorted(unknown)}")

    monthly = rebase(index, INDEX_COLUMNS)
    # A left join keeps every index month; online shares before 2021 have no index to sit beside.
    monthly = monthly.merge(tidy_online(online_raw), on=["sector_code", "month"], how="left")
    monthly.insert(1, "sector", monthly["sector_code"].map(lambda c: SECTORS[c][0]))
    monthly.insert(2, "kind", monthly["sector_code"].map(lambda c: SECTORS[c][1]))
    monthly = monthly.sort_values(["sector_code", "month"]).reset_index(drop=True)
    check_monthly(monthly)
    return monthly


def check_monthly(monthly: pd.DataFrame) -> None:
    """Sanity checks that would catch a changed or partly downloaded CSO table."""
    if monthly.duplicated(["sector_code", "month"]).any():
        raise ValueError("duplicate sector and month rows")
    if monthly[INDEX_COLUMNS].isna().any().any():
        raise ValueError("an index value is missing")
    if (monthly[INDEX_COLUMNS] <= 0).any().any():
        raise ValueError("an index value is zero or negative")
    share = monthly["online_share"].dropna()
    if ((share < 0) | (share > 100)).any():
        raise ValueError("an online share is outside 0-100%")
    months = monthly.groupby("sector_code")["month"].agg(["min", "max", "count"])
    if months[["min", "max", "count"]].nunique().max() != 1:
        raise ValueError("sectors do not all cover the same months")
    first, last, count = months.iloc[0]
    expected = len(pd.date_range(first, last, freq="MS"))
    if count != expected:
        raise ValueError("there is a gap in the monthly series")


def build_online_history(online_raw: pd.DataFrame) -> pd.DataFrame:
    """Online share for every month RSM07 covers (it starts in Dec 2018, before the index)."""
    online = tidy_online(online_raw)
    online = online[online["sector_code"].isin(SECTORS)]
    return online.sort_values(["sector_code", "month"]).reset_index(drop=True)
