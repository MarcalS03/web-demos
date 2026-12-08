"""Small hand-made tables in the same shape as the CSO CSVs."""

import pandas as pd

from pipeline.clean import SECTOR_COLUMN
from pipeline.config import STATISTICS


def months(start: str, end: str) -> list[pd.Timestamp]:
    return list(pd.date_range(start, end, freq="MS"))


def index_raw(series: dict[str, dict[str, list[float]]], start: str) -> pd.DataFrame:
    """CSO RSM08-style long rows. series = {sector_code: {measure: [values by month]}}.

    Measures not given get the volume_raw values, so every statistic is present.
    """
    by_measure = {measure: code for code, measure in STATISTICS.items()}
    rows = []
    for sector, measures in series.items():
        length = len(next(iter(measures.values())))
        for measure in STATISTICS.values():
            values = measures.get(measure, measures.get("volume_raw"))
            for month, value in zip(pd.date_range(start, periods=length, freq="MS"), values):
                rows.append({
                    "STATISTIC": by_measure[measure],
                    "TLIST(M1)": month.strftime("%Y%m"),
                    SECTOR_COLUMN: sector,
                    "VALUE": value,
                })
    # A percentage-change statistic the pipeline must ignore.
    rows.append({"STATISTIC": "RSM08C06", "TLIST(M1)": "202101", SECTOR_COLUMN: sector,
                 "VALUE": None})
    return pd.DataFrame(rows)


def online_raw(series: dict[str, list[float | None]], start: str) -> pd.DataFrame:
    """CSO RSM07-style long rows."""
    rows = []
    for sector, values in series.items():
        for month, value in zip(pd.date_range(start, periods=len(values), freq="MS"), values):
            rows.append({"STATISTIC": "RSM07", "TLIST(M1)": month.strftime("%Y%m"),
                         SECTOR_COLUMN: sector, "VALUE": value})
    return pd.DataFrame(rows)


def sector_frame(values: dict[str, list[float]], start: str, code: str = "X1320") -> pd.DataFrame:
    """A tidy monthly frame (as clean.build_monthly returns) for a single sector."""
    length = len(next(iter(values.values())))
    frame = pd.DataFrame({"sector_code": code,
                          "month": pd.date_range(start, periods=length, freq="MS")})
    for column, column_values in values.items():
        frame[column] = column_values
    return frame
