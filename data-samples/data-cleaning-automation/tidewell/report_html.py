"""The monthly report as one static web page: report/index.html.

Charts are inline SVG drawn here, so the page needs no JavaScript and no chart
library, opens straight from disk, and works on GitHub Pages. Every chart has a
"Show as table" view with the same numbers. Fonts and the icon live in
report/assets/ next to the page.
"""

from __future__ import annotations

import math
from html import escape
from pathlib import Path

from . import config
from .metrics import DATE_UNKNOWN, Report, unconverted_note

NAVY = "#13315c"
ACCENT = "#cc4a0a"
GRID = "#e1e6ee"
AXIS_TEXT = "#5a6b85"
INK = "#0b2545"


# ----------------------------------------------------------------------------
# Number formatting
# ----------------------------------------------------------------------------


def eur(value: float | None, decimals: int = 0) -> str:
    if value is None or math.isnan(value):
        return "-"
    return f"€{value:,.{decimals}f}"


def plural(count: int, singular: str, plural_form: str) -> str:
    return f"{count} {singular if count == 1 else plural_form}"


def eur_short(value: float) -> str:
    if abs(value) >= 10_000:
        return f"€{value / 1000:,.1f}k"
    return f"€{value:,.0f}"


def long_date(d) -> str:
    return f"{d.day} {d:%B %Y}"


def pct(value: float) -> str:
    return f"{value:.0%}"


def change(now: float, before: float) -> tuple[str, str]:
    """("+29% on October", "up") style text, plus the direction."""
    if not before:
        return "", "flat"
    delta = now / before - 1
    if abs(delta) < 0.005:
        return "Same as last month", "flat"
    return f"{delta:+.0%}", "up" if delta > 0 else "down"


def _nice_max(value: float) -> tuple[float, float]:
    """A round axis maximum and tick step above ``value``."""
    if value <= 0:
        return 1, 1
    raw = value / 4
    magnitude = 10 ** math.floor(math.log10(raw))
    step = next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= raw)
    return step * math.ceil(value / step), step


def _tick(value: float, money: bool) -> str:
    if money:
        return f"€{value / 1000:g}k" if value >= 1000 else f"€{value:g}"
    return f"{value:g}"


# ----------------------------------------------------------------------------
# Charts
# ----------------------------------------------------------------------------


def _bar_path(x: float, y: float, w: float, h: float, r: float = 4) -> str:
    """A bar with a rounded top (the data end) and a square base."""
    r = min(r, h, w / 2)
    return (
        f"M{x:.1f},{y + h:.1f} V{y + r:.1f} Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f} "
        f"H{x + w - r:.1f} Q{x + w:.1f},{y:.1f} {x + w:.1f},{y + r:.1f} V{y + h:.1f} Z"
    )


def _hbar_path(x: float, y: float, w: float, h: float, r: float = 4) -> str:
    r = min(r, w, h / 2)
    return (
        f"M{x:.1f},{y:.1f} H{x + w - r:.1f} Q{x + w:.1f},{y:.1f} {x + w:.1f},{y + r:.1f} "
        f"V{y + h - r:.1f} Q{x + w:.1f},{y + h:.1f} {x + w - r:.1f},{y + h:.1f} H{x:.1f} Z"
    )


def column_chart(items: list[tuple[str, float, bool]], title: str, money: bool, value_fmt) -> str:
    """Vertical columns from one baseline. ``items`` is (label, value, highlight)."""
    width, height = 520, 230
    left, right, top, bottom = 44, 8, 26, 30
    plot_w, plot_h = width - left - right, height - top - bottom
    vmax, step = _nice_max(max(v for _, v, _ in items))
    band = plot_w / len(items)
    bar_w = min(34.0, band * 0.5)
    parts = [f'<svg class="chart" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">']
    ticks = int(round(vmax / step))
    for k in range(ticks + 1):
        y = top + plot_h - plot_h * k / ticks
        parts.append(
            f'<line x1="{left}" x2="{width - right}" y1="{y:.1f}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" class="tick">{_tick(step * k, money)}</text>'
        )
    for i, (label, value, highlight) in enumerate(items):
        h = plot_h * value / vmax
        x = left + band * i + (band - bar_w) / 2
        y = top + plot_h - h
        colour = ACCENT if highlight else NAVY
        parts.append(
            f'<g class="mark"><title>{escape(label)}: {escape(value_fmt(value))}</title>'
            f'<rect x="{left + band * i:.1f}" y="{top}" width="{band:.1f}" height="{plot_h}" fill="transparent"/>'
            f'<path d="{_bar_path(x, y, bar_w, h)}" fill="{colour}"/></g>'
        )
        parts.append(
            f'<text x="{x + bar_w / 2:.1f}" y="{y - 7:.1f}" text-anchor="middle" class="value">'
            f"{escape(value_fmt(value))}</text>"
        )
        parts.append(
            f'<text x="{x + bar_w / 2:.1f}" y="{height - 9}" text-anchor="middle" class="label'
            f'{" label--hl" if highlight else ""}">{escape(label)}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def bar_chart(items: list[tuple[str, str, float]], title: str, value_fmt) -> str:
    """Horizontal bars, longest first, built from HTML so the text stays full size on phones.

    ``items`` is (label, sub-label, value). The first bar is the highlight.
    """
    vmax = max((v for *_, v in items), default=1) or 1
    rows = []
    for i, (label, sub, value) in enumerate(items):
        share = max(value / vmax * 100, 0.8)
        rows.append(
            f'<li class="hbar" title="{escape(label)}: {escape(value_fmt(value))} ({escape(sub)})">'
            f'<span class="hbar__label"><b>{escape(label)}</b><small>{escape(sub)}</small></span>'
            f'<span class="hbar__track"><span class="hbar__fill{" hbar__fill--hl" if i == 0 else ""}" '
            f'style="width:{share:.1f}%"></span><span class="hbar__value">{escape(value_fmt(value))}</span></span></li>'
        )
    return f'<ul class="hbars" role="img" aria-label="{escape(title)}">{"".join(rows)}</ul>'


def table(headers: list[str], rows: list[list[str]], numeric: set[int] | None = None, caption: str = "") -> str:
    numeric = numeric or set()
    head = "".join(
        f'<th scope="col"{" class=num" if i in numeric else ""}>{escape(h)}</th>' for i, h in enumerate(headers)
    )
    body = "".join(
        "<tr>"
        + "".join(f"<td{' class=num' if i in numeric else ''}>{escape(str(c))}</td>" for i, c in enumerate(r))
        + "</tr>"
        for r in rows
    )
    cap = f"<caption>{escape(caption)}</caption>" if caption else ""
    return f'<div class="table-wrap"><table>{cap}<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def chart_table(headers, rows, numeric=None) -> str:
    return f'<details class="as-table"><summary>Show as table</summary>{table(headers, rows, numeric)}</details>'


# ----------------------------------------------------------------------------
# Page
# ----------------------------------------------------------------------------


def _kpi(label: str, value: str, note: str = "", tone: str = "", direction: str = "") -> str:
    arrow = {"up": "▲ ", "down": "▼ "}.get(direction, "")
    note_html = f'<p class="kpi__note kpi__note--{tone}">{arrow}{escape(note)}</p>' if note else ""
    return f'<div class="kpi"><p class="kpi__label">{escape(label)}</p><p class="kpi__value">{escape(value)}</p>{note_html}</div>'


def render(report: Report, excel_name: str) -> str:
    q = report.quality
    prev_short = report.previous_name.split(" ")[0]
    jobs_change, jobs_dir = change(report.jobs, report.jobs_previous)
    rev_change, rev_dir = change(report.revenue, report.revenue_previous)
    overdue = report.unpaid[report.unpaid["days_overdue"].fillna(0) > 0]

    kpis = "".join(
        [
            _kpi(
                "Jobs completed",
                f"{report.jobs}",
                f"{jobs_change} on {prev_short}" if jobs_change else "",
                "good" if jobs_dir == "up" else "bad",
                jobs_dir,
            ),
            _kpi(
                "Revenue (ex VAT)",
                eur_short(report.revenue),
                f"{rev_change} on {prev_short}" if rev_change else "",
                "good" if rev_dir == "up" else "bad",
                rev_dir,
            ),
            _kpi("Average invoice", eur(report.average_invoice), f"{report.invoices_issued} invoices issued"),
            _kpi(
                "Owed to you",
                eur_short(report.unpaid_total),
                f"{plural(len(report.unpaid), 'unpaid invoice', 'unpaid invoices')}, {len(overdue)} overdue"
                + (f", plus {unconverted_note(report)}" if report.unpaid_unconverted_count else ""),
                "warn",
            ),
            _kpi(
                "Returning customers",
                pct(report.returning_customers / report.customers_served if report.customers_served else 0),
                f"{report.returning_customers} of {report.customers_served} had used you before",
            ),
        ]
    )

    weeks = column_chart([(w.label, w.jobs, False) for w in report.weeks], "Jobs completed each week", False, str)
    weeks_table = chart_table(
        ["Week", "Jobs completed", "Revenue (ex VAT)"],
        [[w.label, w.jobs, eur(w.revenue)] for w in report.weeks],
        {1, 2},
    )
    months = column_chart(
        [(r.label, r.revenue, r.month == report.month) for r in report.months.itertuples()],
        "Revenue each month, ex VAT",
        True,
        eur_short,
    )
    months_table = chart_table(
        ["Month", "Jobs completed", "Revenue (ex VAT)"],
        [[r.label, r.jobs, eur(r.revenue)] for r in report.months.itertuples()],
        {1, 2},
    )
    types = report.job_types[report.job_types["jobs"] > 0]
    type_chart = bar_chart(
        [(r.job_type, f"{r.jobs} job{'s' if r.jobs != 1 else ''}", r.revenue) for r in types.itertuples()],
        "Revenue by job type",
        eur,
    )
    types_table = chart_table(
        ["Job type", "Jobs", "Revenue (ex VAT)"],
        [[r.job_type, r.jobs, eur(r.revenue)] for r in types.itertuples()],
        {1, 2},
    )

    ageing = "".join(
        f'<div class="age age--{i}"><p class="age__label">{escape(r.bucket)}</p>'
        f'<p class="age__value">{eur(r.amount)}</p><p class="age__count">{r.invoices} invoice{"s" if r.invoices != 1 else ""}</p></div>'
        for i, r in enumerate(report.ageing.itertuples())
    )
    undated = int((report.unpaid["bucket"] == DATE_UNKNOWN).sum())
    undated_note = (
        f'<p class="muted">{plural(undated, "unpaid invoice has", "unpaid invoices have")} no readable date, '
        "so the ages above leave them out."
        + (
            f" The euro total does not include {unconverted_note(report)}, as sterling cannot be converted without a date."
            if report.unpaid_unconverted_count
            else ""
        )
        + "</p>"
        if undated
        else ""
    )
    unpaid_rows = [
        [
            r.invoice_no,
            r.customer,
            f"{r.date:%d %b}" if r.date else "Unreadable",
            f"{int(r.days_overdue)} days" if r.days_overdue > 0 else r.bucket,
            eur(r.owed_eur, 2),
        ]
        for r in report.unpaid.head(8).itertuples()
    ]
    unpaid_table = table(["Invoice", "Customer", "Issued", "Overdue", "Owed"], unpaid_rows, {3, 4})
    more_unpaid = len(report.unpaid) - len(unpaid_rows)
    more_note = (
        f'<p class="muted">Plus {more_unpaid} more, all on the "Unpaid invoices" sheet of the Excel report.</p>'
        if more_unpaid > 0
        else ""
    )

    repeat_rows = [[r.name, r.jobs, eur(r.revenue)] for r in report.top_repeat.itertuples()]
    repeat_table = table(["Customer", "Jobs", "Revenue (ex VAT)"], repeat_rows, {1, 2})

    leak_items = []
    if len(report.not_invoiced):
        unpriced = int(report.not_invoiced["estimated_value_eur"].isna().sum())
        extra = f" (plus {unpriced} job with no job type to price)" if unpriced else ""
        leak_items.append(
            f"<li><b>{len(report.not_invoiced)} finished jobs were never invoiced.</b> "
            f"At typical prices that is {eur(report.not_invoiced_value)} incl. VAT not asked for{extra}.</li>"
        )
    if len(report.unmatched_payments):
        count = len(report.unmatched_payments)
        hinted = int(report.unmatched_payments["detail"].str.contains("Possibly").sum())
        if hinted == count:
            hint = "Each has a likely invoice listed, so nobody gets chased for a bill they have paid."
            if count == 1:
                hint = "It has a likely invoice listed, so nobody gets chased for a bill they have paid."
        elif hinted:
            hint = (
                f"{plural(hinted, 'has', 'have')} a likely invoice listed; "
                f"the other {plural(count - hinted, 'needs', 'need')} checking with the bank."
            )
        else:
            hint = "None has an open invoice for the same amount, so each needs checking with the bank."
            if count == 1:
                hint = "It has no open invoice for the same amount, so it needs checking with the bank."
        leak_items.append(
            f"<li><b>{plural(count, 'bank payment matches', 'bank payments match')} no invoice.</b> {hint}</li>"
        )
    if len(report.held):
        h = report.held.iloc[0]
        leak_items.append(
            f"<li><b>{len(report.held)} invoice amount to confirm:</b> {escape(h['invoice_no'])} says "
            f"{eur(h['gross_eur'], 2)} for {escape(h['job_type'].lower())}. It is left out of the totals "
            "until the office checks it.</li>"
        )

    review = q["review_table"]
    fixed = q["fixed_table"]
    fixed_rows = [[r.what, f"{r.count:,}"] for r in fixed.itertuples()]
    review_rows = [[r.what, f"{r.count:,}"] for r in review.itertuples()]
    sources = "".join(f"<li>{escape(s)}: {n:,} rows</li>" for s, n in q["rows_in_by_source"].items())

    return f"""<!doctype html>
<html lang="en-IE">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tidewell monthly report, {escape(report.month_name)}</title>
<meta name="description" content="Monthly jobs, revenue, unpaid invoices and data-quality report for Tidewell Plumbing &amp; Heating, built automatically by a Python cleaning pipeline. Demo with synthetic data.">
<meta name="robots" content="noindex">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<link rel="preload" href="assets/fonts/plus-jakarta-sans-latin-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/fonts/inter-latin-var.woff2" as="font" type="font/woff2" crossorigin>
<style>{CSS}</style>
</head>
<body>
<header class="top">
  <div class="wrap top__inner">
    <div>
      <p class="eyebrow">Monthly report</p>
      <h1>{escape(report.month_name)}</h1>
      <p class="top__sub">{escape(config.BUSINESS_NAME)} · built automatically from 4 exports on {long_date(report.export_date)}</p>
    </div>
    <div class="top__side">
      <a class="button" href="{escape(excel_name)}" download>Download the Excel version</a>
      <p class="demo-note">Demo with synthetic data. The business and its customers are fictional.</p>
    </div>
  </div>
</header>

<main class="wrap">
  <section class="kpis" aria-label="Key numbers">{kpis}</section>

  <section class="card quality" aria-labelledby="quality-title">
    <div class="quality__head">
      <h2 id="quality-title">Data clean-up: before and after</h2>
      <p class="muted">Four exports from four tools, merged and checked by one command.</p>
    </div>
    <div class="quality__grid">
      <div class="ba">
        <div class="ba__side ba__side--before"><p class="ba__value">{pct(q["ready_before"])}</p><p>of rows ready to use as exported</p></div>
        <div class="ba__arrow" aria-hidden="true">→</div>
        <div class="ba__side ba__side--after"><p class="ba__value">{pct(q["ready_after"])}</p><p>of records ready to use after cleaning</p></div>
      </div>
      <ul class="facts">
        <li><b>{q["rows_in"]:,}</b> rows in, <b>{q["records_out"]:,}</b> clean records out</li>
        <li><b>{q["duplicates_removed"]}</b> duplicate rows and <b>{q["junk_rows_removed"]}</b> junk rows removed</li>
        <li><b>{q["values_fixed"]:,}</b> fixes to dates, names, amounts and links</li>
        <li><b>{q["customer_spellings"]}</b> name spellings matched to <b>{q["customers"]}</b> real customers</li>
        <li><b>{q["issues_to_check"]}</b> things only a person can decide, listed below</li>
      </ul>
    </div>
  </section>

  <div class="grid grid--2">
    <section class="card" aria-labelledby="weeks-title">
      <h2 id="weeks-title">Jobs completed each week</h2>
      <p class="muted">{escape(report.month_name)}</p>
      {weeks}{weeks_table}
    </section>
    <section class="card" aria-labelledby="months-title">
      <h2 id="months-title">Revenue each month</h2>
      <p class="muted">Ex VAT, sterling jobs converted to euro. {escape(report.month_name.split(" ")[0])} highlighted.</p>
      {months}{months_table}
    </section>
  </div>

  <div class="grid grid--2">
    <section class="card" aria-labelledby="types-title">
      <h2 id="types-title">What work paid in {escape(report.month_name.split(" ")[0])}</h2>
      <p class="muted">Revenue ex VAT by job type, and how many jobs.</p>
      {type_chart}{types_table}
    </section>
    <section class="card" aria-labelledby="repeat-title">
      <h2 id="repeat-title">Customers who come back</h2>
      <p class="muted">Since {report.months.iloc[0]["label"]}: <b>{report.repeat_customers}</b> of {report.customers_total} customers booked more than once, and brought in <b>{pct(report.repeat_revenue_share)}</b> of revenue.</p>
      {repeat_table}
    </section>
  </div>

  <section class="card" aria-labelledby="owed-title">
    <h2 id="owed-title">Who still owes you</h2>
    <p class="muted">Unpaid invoices on {long_date(report.export_date)}, incl. VAT. Payment terms are {config.PAYMENT_TERMS_DAYS} days.</p>
    <div class="ageing">{ageing}</div>{undated_note}
    {unpaid_table}{more_note}
  </section>

  <div class="grid grid--2">
    <section class="card card--alert" aria-labelledby="leak-title">
      <h2 id="leak-title">Money slipping through</h2>
      <ul class="leaks">{"".join(leak_items)}</ul>
    </section>
    <section class="card" aria-labelledby="check-title">
      <h2 id="check-title">For the office to check</h2>
      <p class="muted">Every item, with the file and row it came from, is on the "Issues to check" sheet.</p>
      {table(["What", "How many"], review_rows, {1})}
    </section>
  </div>

  <section class="card" aria-labelledby="fixed-title">
    <h2 id="fixed-title">What the clean-up fixed</h2>
    <div class="grid grid--2 grid--tight">
      {table(["Fix", "Count"], fixed_rows, {1})}
      <div class="method">
        <h3>The exports that went in</h3>
        <ul>{sources}</ul>
        <h3>How the numbers are worked out</h3>
        <ul>
          <li>Revenue is the invoice's net amount in euro, in the month it was issued. Void invoices and amounts held for checking are left out.</li>
          <li>Sterling invoices (Newry jobs) are converted at the month's rate set in the pipeline's settings.</li>
          <li>A payment counts when the bank shows it, matched to its invoice by number, or by amount and name.</li>
          <li>Jobs count in the month they were done, when completed.</li>
        </ul>
      </div>
    </div>
  </section>
</main>

<footer class="foot">
  <div class="wrap">
    <p>Generated by <code>python clean.py</code> from the raw exports in <code>data/raw/</code>. Re-run it after next month's exports and this page, the Excel report and the clean data all update.</p>
    <p>{escape(config.BUSINESS_NAME)} is a fictional business and all data in this report is synthetic, made by a seeded generator for this portfolio sample.</p>
  </div>
</footer>
</body>
</html>
"""


CSS = """
@font-face { font-family: "Plus Jakarta Sans"; font-weight: 700 800; font-display: swap;
  src: url("assets/fonts/plus-jakarta-sans-latin-var.woff2") format("woff2"); }
@font-face { font-family: "Inter"; font-weight: 400 700; font-display: swap;
  src: url("assets/fonts/inter-latin-var.woff2") format("woff2"); }
:root {
  --navy: #0b2545; --navy-2: #13315c; --text: #33445e; --muted: #5a6b85;
  --orange: #cc4a0a; --orange-text: #b53f09; --mist: #e7eef8; --paper: #f7f8fa; --line: #e1e6ee;
  --good: #2b8a3e; --bad: #b42318; --warn-bg: #fff4e8; --white: #fff;
  --head: "Plus Jakarta Sans", "Segoe UI", system-ui, sans-serif;
  --body: "Inter", "Segoe UI", system-ui, sans-serif;
}
*, *::before, *::after { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--paper); color: var(--text); font: 15px/1.55 var(--body); }
h1, h2, h3 { font-family: var(--head); color: var(--navy); line-height: 1.2; margin: 0; }
h2 { font-size: 19px; letter-spacing: -0.01em; }
h3 { font-size: 14px; margin: 14px 0 6px; }
p { margin: 0; }
code { font-size: 13px; background: var(--mist); padding: 1px 5px; border-radius: 4px; }
.wrap { max-width: 1180px; margin: 0 auto; padding: 0 16px; }
.muted { color: var(--muted); font-size: 13.5px; margin-top: 4px; }

.top { background: var(--navy); color: #dbe5f3; padding: 30px 0 78px; }
.top__inner { display: flex; flex-wrap: wrap; gap: 18px 32px; align-items: flex-end; justify-content: space-between; }
.top h1 { color: #fff; font-size: clamp(30px, 4.4vw, 44px); letter-spacing: -0.02em; margin: 6px 0 8px; }
.eyebrow { font: 700 12.5px/1 var(--body); letter-spacing: .14em; text-transform: uppercase; color: #ffb37a; }
.top__sub { font-size: 15px; }
.top__side { display: grid; gap: 8px; justify-items: end; text-align: right; }
.button { display: inline-block; background: var(--orange); color: #fff; font-weight: 700; font-size: 14.5px;
  text-decoration: none; padding: 11px 18px; border-radius: 10px; }
.button:hover { background: #a93c07; }
.button:focus-visible { outline: 3px solid #ffb37a; outline-offset: 2px; }
.demo-note { font-size: 12.5px; color: #b8c6da; max-width: 300px; }

main { padding: 22px 16px 10px; display: grid; gap: 18px; }
.kpis { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 12px; margin-top: -48px; }
.kpi { background: var(--white); border: 1px solid var(--line); border-radius: 14px; padding: 14px 16px 15px;
  box-shadow: 0 14px 30px -24px rgba(11, 37, 69, .55); }
.kpi__label { font-size: 13px; color: var(--muted); font-weight: 600; }
.kpi__value { font: 800 30px/1.15 var(--head); color: var(--navy); margin: 4px 0 4px; letter-spacing: -0.02em; }
.kpi__note { font-size: 12.5px; color: var(--muted); }
.kpi__note--good { color: var(--good); font-weight: 600; }
.kpi__note--bad { color: var(--bad); font-weight: 600; }
.kpi__note--warn { color: var(--orange-text); font-weight: 600; }

.card { background: var(--white); border: 1px solid var(--line); border-radius: 16px; padding: 20px 22px; min-width: 0; }
.card--alert { border-color: #f3c3a6; background: linear-gradient(var(--warn-bg), var(--white) 60%); }
.grid { display: grid; gap: 18px; }
.grid--2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.grid--tight { gap: 22px; margin-top: 12px; align-items: start; }

.quality__head { display: flex; flex-wrap: wrap; gap: 4px 16px; align-items: baseline; justify-content: space-between; }
.quality__grid { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 24px; align-items: center; margin-top: 14px; }
.ba { display: grid; grid-template-columns: 1fr auto 1fr; gap: 12px; align-items: center; }
.ba__side { border-radius: 14px; padding: 16px 14px; text-align: center; font-size: 13.5px; }
.ba__side--before { background: #fdecea; color: #8f1d14; }
.ba__side--after { background: #e3f4e6; color: #1e6b30; }
.ba__value { font: 800 44px/1.05 var(--head); letter-spacing: -0.03em; margin-bottom: 4px; }
.ba__arrow { font: 800 28px var(--head); color: var(--orange); }
.facts { list-style: none; margin: 0; padding: 0; display: grid; gap: 7px; font-size: 14.5px; }
.facts li { padding-left: 18px; position: relative; }
.facts li::before { content: ""; position: absolute; left: 0; top: 8px; width: 8px; height: 8px; border-radius: 2px; background: var(--navy-2); }
.facts b { color: var(--navy); }

.chart { display: block; width: 100%; height: auto; margin-top: 12px; overflow: visible; }
.chart .tick { font: 11.5px var(--body); fill: #5a6b85; }
.chart .label { font: 600 12.5px var(--body); fill: #33445e; }
.chart .label--hl { fill: #0b2545; font-weight: 700; }
.chart .value { font: 700 12.5px var(--body); fill: #0b2545; }
.chart .mark:hover path { opacity: .82; }
.hbars { list-style: none; margin: 14px 0 0; padding: 0; display: grid; gap: 10px; }
.hbar { display: grid; grid-template-columns: minmax(0, 200px) minmax(0, 1fr); gap: 12px; align-items: center; }
.hbar__label { display: grid; line-height: 1.25; }
.hbar__label b { color: var(--navy); font-size: 13.5px; font-weight: 600; }
.hbar__label small { color: var(--muted); font-size: 12px; }
.hbar__track { display: flex; align-items: center; gap: 8px; min-width: 0; padding-right: 76px; }
.hbar__fill { height: 20px; border-radius: 0 4px 4px 0; background: var(--navy-2); flex: none; }
.hbar__fill--hl { background: var(--orange); }
.hbar__value { flex: none; font-weight: 700; font-size: 12.5px; color: var(--navy); white-space: nowrap; font-variant-numeric: tabular-nums; }

.as-table { margin-top: 8px; font-size: 13px; }
.as-table summary { cursor: pointer; color: var(--muted); width: max-content; }
.as-table summary:focus-visible { outline: 2px solid var(--orange); outline-offset: 2px; }
.table-wrap { overflow-x: auto; margin-top: 10px; }
table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
caption { text-align: left; font-weight: 700; padding-bottom: 6px; }
th, td { padding: 8px 10px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }
th { font-size: 12px; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); font-weight: 700; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
tbody tr:last-child td { border-bottom: 0; }

.ageing { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin: 14px 0 6px; }
.age { border-radius: 12px; padding: 12px 14px; background: var(--paper); border: 1px solid var(--line); border-top-width: 4px; }
.age--0 { border-top-color: #9fb0c8; } .age--1 { border-top-color: #f0a35e; }
.age--2 { border-top-color: #d9661f; } .age--3 { border-top-color: #b42318; }
.age__label { font-size: 12.5px; color: var(--muted); font-weight: 600; }
.age__value { font: 800 22px/1.2 var(--head); color: var(--navy); margin-top: 2px; }
.age__count { font-size: 12.5px; color: var(--muted); }

.leaks { margin: 12px 0 0; padding-left: 18px; display: grid; gap: 10px; }
.leaks b { color: var(--navy); }
.method ul { margin: 0; padding-left: 18px; font-size: 13.5px; display: grid; gap: 4px; }
.method h3:first-child { margin-top: 0; }

.foot { padding: 18px 0 40px; color: var(--muted); font-size: 13px; }
.foot p + p { margin-top: 6px; }

@media (max-width: 1000px) {
  /* Five cards as three over two, with no empty cell. */
  .kpis { grid-template-columns: repeat(6, minmax(0, 1fr)); }
  .kpi { grid-column: span 2; }
  .kpi:nth-child(n+4) { grid-column: span 3; }
  /* The button and note drop below the title here, so they line up with it on the left. */
  .top__side { justify-items: start; text-align: left; }
}
@media (max-width: 760px) {
  .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); margin-top: -36px; }
  .kpi, .kpi:nth-child(n+4) { grid-column: auto; }
  .kpi:last-child:nth-child(odd) { grid-column: 1 / -1; }
  .kpi__value { font-size: 25px; }
  .grid--2, .quality__grid { grid-template-columns: minmax(0, 1fr); }
  .ageing { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .card { padding: 16px; }
  .ba__value { font-size: 36px; }
  .chart .tick { font-size: 17px; }
  .chart .label, .chart .value { font-size: 18px; }
  .hbar { grid-template-columns: minmax(0, 150px) minmax(0, 1fr); }
}
@media print {
  body { background: #fff; }
  .button, .as-table { display: none; }
  .card { break-inside: avoid; }
}
"""


def write_html(report: Report, out_dir: Path, excel_name: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "index.html"
    path.write_text(render(report, excel_name), encoding="utf-8")
    return path
