"""Every number the dashboard shows, computed from the tidy monthly table.

Each function takes a DataFrame and returns plain numbers, so the tests can check them on small
hand-made tables. The headline findings are written from these numbers, never typed by hand.
"""

import pandas as pd

from .config import BASE_YEAR, DEFAULT_SECTOR, SECTORS

MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August",
               "September", "October", "November", "December"]


def pct(new: float, old: float) -> float:
    """Percentage change from old to new."""
    return (new / old - 1) * 100


def latest_month(monthly: pd.DataFrame) -> pd.Timestamp:
    return monthly["month"].max()


def full_years(monthly: pd.DataFrame, since: int = BASE_YEAR) -> list[int]:
    """Calendar years from `since` on that have all 12 months."""
    counts = monthly.groupby(monthly["month"].dt.year)["month"].nunique()
    return [int(year) for year, n in counts.items() if n == 12 and year >= since]


def since_base(sector: pd.DataFrame) -> dict:
    """Latest seasonally adjusted value and volume against the base-year average (= 100).

    price_effect is how much more the same goods cost: the value index over the volume index.
    """
    last = sector.loc[sector["month"].idxmax()]
    return {
        "value": last["value_sa"] - 100,
        "volume": last["volume_sa"] - 100,
        "price_effect": pct(last["value_sa"], last["volume_sa"]),
    }


def year_to_date(sector: pd.DataFrame) -> dict:
    """Unadjusted volume and value so far this year against the same months last year."""
    last = sector["month"].max()
    this_year = sector[(sector["month"].dt.year == last.year) & (sector["month"] <= last)]
    months = this_year["month"].dt.month
    last_year = sector[(sector["month"].dt.year == last.year - 1)
                       & sector["month"].dt.month.isin(months)]
    if len(last_year) != len(this_year):
        raise ValueError("last year is missing some of this year's months")
    return {
        "year": int(last.year),
        "through_month": int(last.month),
        "volume": pct(this_year["volume_raw"].mean(), last_year["volume_raw"].mean()),
        "value": pct(this_year["value_raw"].mean(), last_year["value_raw"].mean()),
    }


def seasonality(sector: pd.DataFrame, years: list[int]) -> list[float]:
    """Typical month as % of an average month, from unadjusted volume over complete years.

    Each year is first divided by its own average, so growth from year to year does not leak
    into the seasonal pattern. The 12 results therefore average exactly 100.
    """
    rows = sector[sector["month"].dt.year.isin(years)].copy()
    year = rows["month"].dt.year
    rows["relative"] = rows["volume_raw"] / rows.groupby(year)["volume_raw"].transform("mean") * 100
    by_month = rows.groupby(rows["month"].dt.month)["relative"].mean()
    if list(by_month.index) != list(range(1, 13)):
        raise ValueError("seasonality needs every calendar month")
    return by_month.tolist()


def annual_change(sector: pd.DataFrame, from_year: int, to_year: int) -> float:
    """Change in average unadjusted volume between two complete years."""
    year = sector["month"].dt.year
    return pct(sector.loc[year == to_year, "volume_raw"].mean(),
               sector.loc[year == from_year, "volume_raw"].mean())


def online_summary(online: pd.DataFrame) -> dict | None:
    """Latest, 2019 average and peak online share for one sector, or None if never published."""
    known = online.dropna(subset=["online_share"])
    if known.empty:
        return None
    last = known.loc[known["month"].idxmax()]
    peak = known.loc[known["online_share"].idxmax()]
    in_2019 = known[known["month"].dt.year == 2019]["online_share"]
    return {
        "latest": float(last["online_share"]),
        "latest_month": last["month"].strftime("%Y-%m"),
        "avg_2019": float(in_2019.mean()) if len(in_2019) == 12 else None,
        "peak": float(peak["online_share"]),
        "peak_month": peak["month"].strftime("%Y-%m"),
    }


def summarise(monthly: pd.DataFrame, online: pd.DataFrame) -> pd.DataFrame:
    """One row per sector with every headline number."""
    years = full_years(monthly)
    rows = []
    for code, sector in monthly.groupby("sector_code", sort=False):
        season = seasonality(sector, years)
        online_info = online_summary(online[online["sector_code"] == code])
        base = since_base(sector)
        ytd = year_to_date(sector)
        rows.append({
            "sector_code": code,
            "sector": SECTORS[code][0],
            "kind": SECTORS[code][1],
            "value_vs_base": base["value"],
            "volume_vs_base": base["volume"],
            "price_effect": base["price_effect"],
            "ytd_volume": ytd["volume"],
            "ytd_value": ytd["value"],
            "change_since_base": annual_change(sector, BASE_YEAR, years[-1]),
            "busiest_month": season.index(max(season)) + 1,
            "quietest_month": season.index(min(season)) + 1,
            **{f"season_{m:02d}": value for m, value in enumerate(season, start=1)},
            "online_latest": online_info["latest"] if online_info else None,
            "online_latest_month": online_info["latest_month"] if online_info else None,
            "online_2019": online_info["avg_2019"] if online_info else None,
            "online_peak": online_info["peak"] if online_info else None,
            "online_peak_month": online_info["peak_month"] if online_info else None,
        })
    return pd.DataFrame(rows)


def _times(index_points: float) -> str:
    """A seasonal index (100 = typical month) as a multiple, e.g. 146 -> '1.5x'."""
    return f"{index_points / 100:.1f}x"


def _month_label(month: str) -> str:
    """'2026-10' -> 'October 2026'."""
    stamp = pd.Timestamp(month + "-01")
    return f"{MONTH_NAMES[stamp.month - 1]} {stamp.year}"


def findings(summary: pd.DataFrame, monthly: pd.DataFrame) -> list[dict]:
    """Five plain-English headline findings for a small-business reader."""
    by_code = summary.set_index("sector_code")
    total = by_code.loc[DEFAULT_SECTOR]
    sectors = summary[summary["kind"] == "sector"]
    last = latest_month(monthly)
    last_label = f"{MONTH_NAMES[last.month - 1]} {last.year}"
    years = full_years(monthly)
    first_year, last_year = years[0], years[-1]

    # 1. Prices versus volume.
    prices = {
        "title": "Close to half of the extra takings is higher prices" if
        0.35 <= total["price_effect"] / total["value_vs_base"] <= 0.65 else
        "Higher prices explain part of the extra takings",
        "text": (f"In {last_label}, retail sales (excluding motor trades) were worth "
                 f"{total['value_vs_base']:.0f}% more than in an average month of {BASE_YEAR}, "
                 f"but only {total['volume_vs_base']:.0f}% more goods were sold. "
                 f"The same basket now costs about {total['price_effect']:.0f}% more, so check "
                 f"your own sales growth against price rises before reading it as new custom."),
    }

    # 2. December peak.
    top_dec = sectors.sort_values("season_12", ascending=False).iloc[:2]
    grocers = by_code.loc["4711"]
    december = {
        "title": f"December sells {_times(total['season_12'])} a typical month",
        "text": (f"Across retail (excluding motor trades), December sells "
                 f"{_times(total['season_12'])} an average month ({first_year}-{last_year}). "
                 f"The spike is sharpest for {top_dec.iloc[0]['sector'].lower()} "
                 f"({_times(top_dec.iloc[0]['season_12'])}) and "
                 f"{top_dec.iloc[1]['sector'].lower()} ({_times(top_dec.iloc[1]['season_12'])}), "
                 f"and mildest for supermarkets ({_times(grocers['season_12'])}). "
                 f"Order stock and book extra staff by October."),
    }

    # 3. January dip.
    january_quietest = int((sectors["quietest_month"] == 1).sum())
    deepest = sectors.sort_values("season_01").iloc[0]
    if int(total["quietest_month"]) != 1:
        raise ValueError("the January finding assumes January is the quietest month overall")
    january = {
        "title": "January is the quietest month of the year",
        "text": (f"Retail volume in January is {_times(total['season_01'])} an average month, "
                 f"and it is the quietest month for {january_quietest} of the "
                 f"{len(sectors)} sectors. {deepest['sector']} dip hardest, to "
                 f"{_times(deepest['season_01'])}. "
                 f"It is the natural time for repairs, training, stocktakes and staff holidays, "
                 f"and for keeping cash in hand after Christmas."),
    }

    # 4. Online share.
    with_online = sectors.dropna(subset=["online_latest"]).sort_values("online_latest",
                                                                         ascending=False)
    leader = with_online.iloc[0]
    online = {
        "title": f"About {total['online_latest']:.0f}% of sales happen online",
        "text": (f"Online sales were {total['online_latest']:.1f}% of retail turnover "
                 f"(excluding motor trades) in {_month_label(total['online_latest_month'])}, up from "
                 f"{total['online_2019']:.1f}% in 2019 and well below the "
                 f"{total['online_peak']:.1f}% lockdown peak of "
                 f"{_month_label(total['online_peak_month'])}. "
                 f"{leader['sector']} lead at {leader['online_latest']:.0f}%. "
                 f"A web shop is worth having, but most trade still happens in person."),
    }

    # 5. Winners and losers.
    ranked = sectors.sort_values("change_since_base", ascending=False)
    up, down = ranked.iloc[:2], ranked.iloc[::-1].iloc[:2]
    if not (up["change_since_base"] > 0).all() or not (down["change_since_base"] < 0).all():
        raise ValueError("the winners and losers finding needs two rising and two falling sectors")
    movers = {
        "title": f"{up.iloc[0]['sector']} up, {down.iloc[0]['sector'].lower()} down",
        "text": (f"By volume, {up.iloc[0]['sector'].lower()} sold "
                 f"{up.iloc[0]['change_since_base']:.0f}% more in {last_year} than in "
                 f"{first_year}, and {up.iloc[1]['sector'].lower()} "
                 f"{up.iloc[1]['change_since_base']:.0f}% more. "
                 f"{down.iloc[0]['sector']} sold {-down.iloc[0]['change_since_base']:.0f}% less "
                 f"and {down.iloc[1]['sector'].lower()} "
                 f"{-down.iloc[1]['change_since_base']:.0f}% less. "
                 f"Pick your own sector above to see where it sits."),
    }
    return [prices, december, january, online, movers]
