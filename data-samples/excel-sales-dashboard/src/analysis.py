"""Turn the clean sales lines into the KPIs and summary tables behind the dashboard.

Definitions used throughout:
- Net sales: sum of line totals, so refunds (negative lines) are already taken off.
- Order: a receipt with at least one sale line; refund receipts are not orders.
- Average order value: gross sales on orders divided by the number of orders.
- Daypart: supper is any bill paid from 18:00 on Thursday to Saturday; everything else is daytime.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

from menu import CATEGORIES

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
SUPPER_FROM_HOUR = 18


def add_fields(clean: pd.DataFrame) -> pd.DataFrame:
    df = clean.copy()
    df["date"] = df["timestamp"].dt.normalize()
    df["month"] = df["timestamp"].dt.month
    df["weekday"] = df["timestamp"].dt.day_of_week
    df["hour"] = df["timestamp"].dt.hour
    df["daypart"] = (df["hour"] >= SUPPER_FROM_HOUR).map({True: "Supper", False: "Daytime"})
    return df


@dataclass
class Summary:
    kpis: dict
    monthly: pd.DataFrame
    weekday: pd.DataFrame
    hourly: pd.DataFrame
    heatmap: pd.DataFrame
    products: pd.DataFrame
    categories: pd.DataFrame
    dayparts: pd.DataFrame
    payments: pd.DataFrame


def summarise(clean: pd.DataFrame) -> Summary:
    df = add_fields(clean)
    sales = df[~df["is_refund"]]
    refunds = df[df["is_refund"]]
    orders = sales.groupby("receipt").agg(timestamp=("timestamp", "first"), value=("line_total", "sum"),
                                          items=("qty", "sum"))
    orders = add_fields(orders.reset_index())
    trading_days = df["date"].nunique()

    net = round(df["line_total"].sum(), 2)
    kpis = {
        "net_sales": net,
        "gross_sales": round(sales["line_total"].sum(), 2),
        "refunds": round(-refunds["line_total"].sum(), 2),
        "refund_lines": int(len(refunds)),
        "orders": int(len(orders)),
        "aov": round(sales["line_total"].sum() / len(orders), 2),
        "items_sold": int(sales["qty"].sum()),
        "items_per_order": round(sales["qty"].sum() / len(orders), 2),
        "trading_days": int(trading_days),
        "orders_per_day": round(len(orders) / trading_days, 1),
        "first_day": df["date"].min().date().isoformat(),
        "last_day": df["date"].max().date().isoformat(),
    }

    monthly = (df.groupby("month").agg(net_sales=("line_total", "sum"))
               .join(orders.groupby("month").agg(orders=("receipt", "count")))
               .join(df.groupby("month").agg(trading_days=("date", "nunique"))))
    monthly["aov"] = sales.groupby("month")["line_total"].sum() / monthly["orders"]
    monthly["mom_change"] = monthly["net_sales"].pct_change()
    monthly["sales_per_day"] = monthly["net_sales"] / monthly["trading_days"]
    monthly.insert(0, "month_name", [MONTHS[m - 1] for m in monthly.index])

    weekday = (df.groupby("weekday").agg(net_sales=("line_total", "sum"), trading_days=("date", "nunique"))
               .join(orders.groupby("weekday").agg(orders=("receipt", "count"))))
    weekday["avg_sales_per_day"] = weekday["net_sales"] / weekday["trading_days"]
    weekday["avg_orders_per_day"] = weekday["orders"] / weekday["trading_days"]
    weekday["share_of_sales"] = weekday["net_sales"] / net
    weekday.insert(0, "weekday_name", [WEEKDAYS[d] for d in weekday.index])

    hourly = orders.groupby("hour").agg(orders=("receipt", "count"), net_sales=("value", "sum"))
    hourly["share_of_orders"] = hourly["orders"] / len(orders)

    # Average orders in each hour of each weekday, over the days the café traded that weekday.
    days_per_weekday = df.groupby("weekday")["date"].nunique()
    heat = orders.pivot_table(index="weekday", columns="hour", values="receipt", aggfunc="count", fill_value=0)
    heatmap = heat.div(days_per_weekday, axis=0)
    heatmap.index = [WEEKDAYS[d] for d in heatmap.index]

    products = (sales.groupby(["item", "category"]).agg(qty=("qty", "sum"), gross_sales=("line_total", "sum"),
                                                        orders=("receipt", "nunique"))
                .reset_index())
    refunded = refunds.groupby("item")["line_total"].sum()
    products["refunds"] = -products["item"].map(refunded).fillna(0.0)
    products["net_sales"] = products["gross_sales"] - products["refunds"]
    products["share_of_sales"] = products["net_sales"] / net
    products = products.sort_values(["net_sales", "item"], ascending=[False, True]).reset_index(drop=True)
    products.index = products.index + 1
    products.index.name = "rank"

    categories = df.groupby("category").agg(net_sales=("line_total", "sum"), qty=("qty", "sum"))
    categories = categories.reindex(CATEGORIES)
    categories["share_of_sales"] = categories["net_sales"] / net

    services = df.groupby(["daypart", "date"])["line_total"].sum().groupby("daypart").agg(["sum", "count", "mean"])
    dayparts = services.rename(columns={"sum": "net_sales", "count": "services", "mean": "sales_per_service"})
    dayparts["share_of_sales"] = dayparts["net_sales"] / net
    dayparts = dayparts.join(orders.groupby("daypart").agg(orders=("receipt", "count"), aov=("value", "mean")))

    payments = orders.groupby(orders["receipt"].map(sales.groupby("receipt")["payment"].first())).agg(
        orders=("receipt", "count"), net_sales=("value", "sum"))
    payments.index.name = "payment"
    payments["share_of_orders"] = payments["orders"] / len(orders)

    return Summary(kpis, monthly, weekday, hourly, heatmap, products, categories, dayparts, payments)


def mess_impact(raw_files: dict[str, list[list[str]]], clean: pd.DataFrame) -> dict:
    """What a naive sum of the raw 'Line Total' column would have said, versus the clean total."""
    naive = 0.0
    for rows in raw_files.values():
        for row in rows[1:]:
            if not any(cell.strip() for cell in row) or row[0].strip().upper() == "TOTAL":
                continue
            naive += float(row[6].replace("€", "") or 0)
    net = round(clean["line_total"].sum(), 2)
    return {"naive_total": round(naive, 2), "clean_total": net, "overstated_by": round(naive - net, 2)}


HOT_DRINKS = {"Flat White", "Americano", "Latte", "Cappuccino", "Pot of Tea", "Hot Chocolate"}
BAKES = {"Fruit Scone, Jam & Cream", "Lemon Drizzle Slice"}


def euro(value: float) -> str:
    """Whole euros, rounding halves up like Excel and JavaScript so every output shows the same figure."""
    return f"€{Decimal(str(value)).quantize(Decimal(1), rounding=ROUND_HALF_UP):,}"


def findings(summary: Summary, clean: pd.DataFrame, impact: dict) -> list[dict]:
    """The 'what the owner should do' list. Every number in the text is computed here."""
    df = add_fields(clean)
    k = summary.kpis
    heat = summary.heatmap
    wd = summary.weekday

    weekend_peak = heat.loc[["Saturday", "Sunday"], [10, 11, 12]].to_numpy().mean()
    weekday_peak = heat.loc[["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]].max(axis=1).mean()

    supper = summary.dayparts.loc["Supper"]
    daytime = summary.dayparts.loc["Daytime"]
    sup = df[df["daypart"] == "Supper"]
    thursday_supper = sup[sup["weekday"] == 3]
    thursday_avg = thursday_supper["line_total"].sum() / thursday_supper["date"].nunique()
    wednesdays = int(wd.loc[2, "trading_days"])
    trial_gain = 0.6 * thursday_avg * wednesdays

    midweek = wd.loc[[0, 1, 2]]
    midweek_days = midweek["trading_days"].sum() / k["trading_days"]
    afternoon = heat.loc[["Monday", "Tuesday", "Wednesday"], [14, 15, 16]].to_numpy().mean()
    sales = df[~df["is_refund"]]
    baskets = sales.groupby("receipt")["item"].agg(set)
    coffee_orders = baskets[baskets.map(lambda items: bool(items & HOT_DRINKS) and items <= HOT_DRINKS | BAKES)]
    with_bake = coffee_orders.map(lambda items: bool(items & BAKES)).mean()

    m = summary.monthly
    best, worst = m["sales_per_day"].idxmax(), m["sales_per_day"].idxmin()
    qty = sales.groupby(["month", "item"])["qty"].sum().unstack(fill_value=0)
    summer, winter = [6, 7, 8], [12, 1, 2]
    oysters = qty.loc[summer, "Carlingford Oysters"].sum() / qty.loc[winter, "Carlingford Oysters"].sum()
    soup = qty.loc[winter, "Soup of the Day"].sum() / qty.loc[summer, "Soup of the Day"].sum()

    return [
        {
            "title": "Staff up for the weekend brunch rush",
            "detail": (f"Saturday and Sunday 10:00-13:00 average {weekend_peak:.0f} orders an hour, against "
                       f"{weekday_peak:.0f} at a weekday's busiest hour. Saturday alone brings in "
                       f"{wd.loc[5, 'share_of_sales']:.0%} of the year's sales. Put an extra person on the floor "
                       "and one on the coffee machine for those three hours."),
        },
        {
            "title": "Suppers pay their way: trial a Wednesday",
            "detail": (f"Three evenings a week bring in {supper['share_of_sales']:.0%} of sales. An average supper "
                       f"service takes {euro(supper['sales_per_service'])}, about the same as a whole daytime "
                       f"service ({euro(daytime['sales_per_service'])}). Even at 60% of a Thursday supper "
                       f"({euro(thursday_avg)}), a Wednesday supper would add about €{trial_gain / 1000:.0f}k a year "
                       "in sales, before staff and food costs."),
        },
        {
            "title": "Give quiet midweek afternoons a reason to visit",
            "detail": (f"Monday to Wednesday are {midweek_days:.0%} of trading days but only "
                       f"{midweek['share_of_sales'].sum():.0%} of sales, and after 14:00 they average "
                       f"{afternoon:.0f} orders an hour. Only {with_bake:.0%} of coffee orders include a scone or "
                       "a slice: a coffee-and-bake deal from 14:00 on those days is a cheap test."),
        },
        {
            "title": "Plan the menu and cash flow around the seasons",
            "detail": (f"{MONTHS[best - 1]} takes {euro(m.loc[best, 'sales_per_day'])} a day and "
                       f"{MONTHS[worst - 1]} {euro(m.loc[worst, 'sales_per_day'])}. Oysters sell "
                       f"{oysters:.0f}x more in summer than in winter, and soup {soup:.1f}x more in winter. "
                       "Lean into a winter soup and chowder menu, and keep some summer takings back for January."),
        },
        {
            "title": "Fix the till exports so the numbers can be trusted",
            "detail": (f"Adding up the raw files as received overstates the year by {euro(impact['overstated_by'])} "
                       "because of duplicated rows and test lines. Export one file per calendar month from the new "
                       "till, do not re-save the CSVs in Excel, and keep product names identical on every button."),
        },
    ]
