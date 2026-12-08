"""The summary page (index.html): the week's changes, key numbers, charts and the run log.

Plain HTML and CSS with inline SVG charts, no JavaScript, so it opens straight from disk
and works on GitHub Pages. Fonts come from assets/fonts next to the page.
"""

from __future__ import annotations

from html import escape
from pathlib import Path

import pandas as pd

from . import config
from .compare import CHANGE_LABELS, highlights
from .summary import Summary

TOP_CHANGES = 12
HEAD = (
    '<tr><th>Change</th><th>Product</th><th>Category</th><th class="n">Was</th><th class="n">Now</th>'
    '<th class="n">Change</th><th class="n">In stock</th><th>Flag</th></tr>'
)


def _num(value: int | float) -> str:
    return f"{value:,}"


def _gbp(value) -> str:
    return "" if value is None or pd.isna(value) else f"£{value:,.2f}"


def _pct(value) -> str:
    if value is None or pd.isna(value):
        return ""
    return f"{'+' if value > 0 else ''}{value:.1f}%"


def _value(kind: str, value) -> str:
    if value is None or pd.isna(value):
        return "–"
    if kind in ("price_up", "price_down", "new_listing", "removed_listing"):
        return _gbp(value)
    return f"{int(value):,}"


def _change_rows(changes: pd.DataFrame) -> str:
    rows = []
    for change in changes.to_dict("records"):
        kind = change["change"]
        pct = change["change_pct"]
        pct_class = "up" if (pct or 0) > 0 else "down" if (pct or 0) < 0 else ""
        if kind in ("stock_down", "stock_up"):
            pct_class = ""  # stock moves are shown neutral; only prices get red/green
        flag = '<span class="flag flag--low">Low stock</span>' if change["low_stock"] else ""
        stock = "" if change["stock_now"] is None or pd.isna(change["stock_now"]) else f"{int(change['stock_now'])}"
        rows.append(
            "<tr>"
            f'<td><span class="chip chip--{kind}">{escape(CHANGE_LABELS[kind])}</span></td>'
            f'<td class="t">{escape(str(change["title"]))}</td>'
            f"<td>{escape(str(change['category'] or ''))}</td>"
            f'<td class="n">{_value(kind, change["old_value"])}</td>'
            f'<td class="n">{_value(kind, change["new_value"])}</td>'
            f'<td class="n {pct_class}">{_pct(pct)}</td>'
            f'<td class="n">{stock}</td>'
            f"<td>{flag}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _columns_svg(bands: list[tuple[str, int]]) -> str:
    """Vertical bars: products per price band."""
    width, height, left, bottom, top = 560, 250, 8, 34, 26
    peak = max((n for _, n in bands), default=1) or 1
    slot = (width - left * 2) / len(bands)
    bar = slot * 0.62
    parts = []
    for i, (label, count) in enumerate(bands):
        h = (height - bottom - top) * count / peak
        x = left + i * slot + (slot - bar) / 2
        y = height - bottom - h
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar:.1f}" height="{h:.1f}" rx="4" class="bar"/>')
        parts.append(f'<text x="{x + bar / 2:.1f}" y="{y - 7:.1f}" class="val">{count:,}</text>')
        parts.append(f'<text x="{x + bar / 2:.1f}" y="{height - 12}" class="lab">{escape(label)}</text>')
    axis = f'<line x1="{left}" x2="{width - left}" y1="{height - bottom}" y2="{height - bottom}" class="axis"/>'
    return (
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Products by price band">'
        + axis
        + "".join(parts)
        + "</svg>"
    )


def _hbars_svg(rows: list[tuple[str, float, int]]) -> str:
    """Horizontal bars: average price for the biggest categories."""
    width, row_h, label_w, value_w = 560, 26, 170, 64
    height = row_h * len(rows) + 6
    peak = max((value for _, value, _ in rows), default=1) or 1
    parts = []
    for i, (label, value, count) in enumerate(rows):
        y = i * row_h + 4
        w = (width - label_w - value_w) * value / peak
        parts.append(
            f'<text x="{label_w - 10}" y="{y + 14}" class="cat">{escape(label)} '
            f'<tspan class="muted">({count})</tspan></text>'
        )
        parts.append(f'<rect x="{label_w}" y="{y + 2}" width="{w:.1f}" height="16" rx="3" class="bar"/>')
        parts.append(f'<text x="{label_w + w + 6:.1f}" y="{y + 15}" class="hval">£{value:.2f}</text>')
    return (
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Average price by category">'
        + "".join(parts)
        + "</svg>"
    )


def _insights(s: Summary) -> list[str]:
    rating = s.by_rating.set_index("rating")["avg_price"]
    named = s.named_categories if not s.named_categories.empty else s.by_category
    biggest = named.iloc[0]
    # Averages over a handful of products mean little, so compare categories with ten or more.
    sizeable = named[named["products"] >= 10]
    among = "Among categories with ten or more"
    if sizeable.empty:
        sizeable, among = named, "Of all categories"
    priciest = sizeable.sort_values("avg_price", ascending=False).iloc[0]
    cheapest = sizeable.sort_values("avg_price").iloc[0]
    if not s.log["pages_failed"] and not s.log["missing_fields"]:
        complete = ", all collected with no failed pages and no fields missing"
    else:
        complete = ""
    notes = [
        f"<b>{_num(s.products)} products in {s.categories} categories</b>{complete}.",
        (
            f"<b>Half the catalogue costs between £{s.price_q1:.2f} and £{s.price_q3:.2f}</b> "
            f"(median £{s.price_median:.2f}, full range £{s.price_min:.2f} to £{s.price_max:.2f})."
        ),
        (
            f"<b>{escape(str(biggest['category']))} is the biggest category</b> with {biggest['products']} products. "
            f"{among}, {escape(str(priciest['category']))} is dearest on average "
            f"(£{priciest['avg_price']:.2f}) and {escape(str(cheapest['category']))} cheapest "
            f"(£{cheapest['avg_price']:.2f})."
        ),
    ]
    if s.placeholder_products:
        placeholders = " and ".join(f"&ldquo;{escape(c)}&rdquo;" for c in sorted(config.PLACEHOLDER_CATEGORIES))
        notes.append(
            f"<b>{_num(s.placeholder_products)} products ({s.placeholder_products / s.products:.0%}) have no real "
            f"genre</b>: the shop files them under the catch-all categories {placeholders}. "
            "They are kept as scraped and left out of the category comparisons."
        )
    if 1 in rating.index and 5 in rating.index:
        notes.append(
            f"<b>Star ratings do not predict price</b>: one-star books average £{rating[1]:.2f} and five-star books "
            f"£{rating[5]:.2f}. Expected here, since the sandbox assigns both at random."
        )
    notes.append(
        f"<b>{s.low_stock} products are down to {config.LOW_STOCK} copies or fewer</b>, "
        f"out of {_num(s.units)} copies in stock across the catalogue."
    )
    return notes


def _log_rows(s: Summary) -> str:
    log = s.log
    minutes, seconds = divmod(int(log["duration_seconds"]), 60)
    cached = int(log.get("cache_hits") or 0)
    took = f"{minutes} min {seconds} s" if minutes else f"{seconds} s"
    requests = f"{_num(log['requests'])} sent"
    if cached:
        # A resumed crawl: pages saved by an earlier, interrupted pass were not fetched again.
        took += " (this pass)"
        requests += f", {_num(cached)} pages reused from the cache of an earlier pass"
    rows = [
        ("Started", log["started_at"]),
        ("Took", took),
        ("robots.txt", log["robots_txt"]),
        ("User-Agent", log["user_agent"]),
        ("Pace", f"one request at a time, {log['delay_seconds']:g} s apart"),
        ("Pages", f"{log['catalogue_pages']} catalogue + {_num(log['product_links'])} product pages"),
        ("Requests", f"{requests}, {log['retries']} retried, {log['pages_failed']} failed"),
        ("Clean-up", f"{log['duplicates_dropped']} duplicates dropped, {log['missing_fields']} missing fields"),
    ]
    return "\n".join(f"<tr><th>{escape(k)}</th><td>{escape(str(v))}</td></tr>" for k, v in rows)


def render(s: Summary, excel_name: str, output_rel: str = "output") -> str:
    if s.previous_date is None:
        compared = "First run, so there is nothing to compare with yet."
    else:
        compared = f"Compared with the run of {s.previous_date:%-d %B %Y}"
        compared += (
            ' <span class="sim">simulated for this demo</span>, because the sandbox never changes.'
            if s.previous_simulated
            else "."
        )
    top = highlights(s.changes, TOP_CHANGES)
    more = (
        f'<details><summary>Show all {len(s.changes)} changes</summary><div class="scroll"><table class="changes">'
        f"<thead>{HEAD}</thead><tbody>{_change_rows(s.changes)}</tbody></table></div></details>"
        if len(s.changes) > len(top)
        else ""
    )
    cats = [
        (str(r["category"]), float(r["avg_price"]), int(r["products"]))
        for r in s.named_categories.head(10).to_dict("records")
    ]
    cats_note = "; catch-all categories left out" if s.placeholder_products else ""
    price_note = f"{s.counts['price_up']} up, {s.counts['price_down']} down"

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Competitor price and stock monitor | Web scraping sample</title>
<meta name="description" content="A polite Python web scraper turns a 1,000-product catalogue into a clean CSV and Excel workbook, and flags price and stock changes since the last run.">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<style>
@font-face {{ font-family: "Manrope"; src: url("assets/fonts/manrope-latin-var.woff2") format("woff2"); font-weight: 200 800; font-display: swap; }}
@font-face {{ font-family: "Inter"; src: url("assets/fonts/inter-latin-var.woff2") format("woff2"); font-weight: 100 900; font-display: swap; }}
:root {{
  --bg: #F7F9FC; --surface: #FFFFFF; --tint: #EEF2F8; --ink: #0F1B2D; --muted: #4A5568; --line: #E3E8F0;
  --blue: #2952CC; --blue-dark: #1F3FA3; --blue-soft: #E8EEFC; --teal: #0F7A6C;
  --red: #B42318; --red-soft: #FDECEA; --green: #1E7B34; --green-soft: #E4F4E8; --amber: #A15C07; --amber-soft: #FDF1DE;
  --radius: 14px; --shadow: 0 20px 40px -28px rgba(15, 27, 45, 0.35);
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--bg); color: var(--ink); font: 15px/1.55 "Inter", system-ui, sans-serif; -webkit-font-smoothing: antialiased; }}
h1, h2, h3 {{ font-family: "Manrope", "Inter", sans-serif; letter-spacing: -0.02em; line-height: 1.15; margin: 0; }}
a {{ color: var(--blue); }}
.wrap {{ max-width: 1160px; margin: 0 auto; padding: 0 24px; }}
.top {{ background: var(--ink); color: #fff; padding: 40px 0 92px; }}
.top .eyebrow {{ font: 700 12px/1 "Manrope"; letter-spacing: .16em; text-transform: uppercase; color: #8fb0ff; }}
.top h1 {{ font-size: clamp(30px, 4.4vw, 44px); font-weight: 800; margin: 12px 0 10px; }}
.top p {{ color: #c9d3e3; max-width: 760px; margin: 0; }}
.sim {{ display: inline-block; background: #FDF1DE; color: #7a4500; font-weight: 700; font-size: 13px; padding: 1px 8px; border-radius: 6px; }}
.downloads {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 22px; }}
.btn {{ display: inline-flex; align-items: center; gap: 8px; font: 700 14px/1 "Inter"; padding: 11px 16px; border-radius: 10px; text-decoration: none; }}
.btn--primary {{ background: var(--blue); color: #fff; }}
.btn--primary:hover {{ background: var(--blue-dark); }}
.btn--ghost {{ border: 1px solid rgba(255,255,255,.28); color: #fff; }}
.btn--ghost:hover {{ background: rgba(255,255,255,.08); }}
main.wrap {{ margin-top: -64px; display: grid; gap: 22px; padding-bottom: 56px; }}
.kpis {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 14px; }}
.kpi {{ background: var(--surface); border: 1px solid var(--line); border-top: 4px solid var(--blue); border-radius: 12px; padding: 14px 16px; box-shadow: var(--shadow); min-width: 0; }}
.kpi small {{ display: block; font-size: 11.5px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--muted); }}
.kpi b {{ display: block; font: 800 30px/1.2 "Manrope"; margin: 4px 0 2px; }}
.kpi span {{ font-size: 13px; color: var(--muted); }}
.card {{ background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); padding: 22px 24px; box-shadow: var(--shadow); min-width: 0; }}
.card h2 {{ font-size: 21px; font-weight: 800; }}
.card .sub {{ color: var(--muted); margin: 4px 0 14px; font-size: 14px; }}
.grid2 {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 22px; }}
.scroll {{ overflow-x: auto; }}
table {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--line); vertical-align: middle; }}
thead th {{ font-size: 11.5px; letter-spacing: .06em; text-transform: uppercase; color: var(--muted); background: #F4F6FA; white-space: nowrap; }}
td.n, th.n {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
td.t {{ min-width: 220px; }}
.changes td:nth-child(3) {{ white-space: nowrap; }}
.changes {{ table-layout: auto; }}
.up {{ color: var(--red); font-weight: 700; }}
.down {{ color: var(--green); font-weight: 700; }}
.chip {{ display: inline-block; font-size: 12px; font-weight: 700; padding: 3px 9px; border-radius: 999px; white-space: nowrap; background: var(--tint); color: var(--ink); }}
.chip--price_up, .chip--sold_out {{ background: var(--red-soft); color: var(--red); }}
.chip--price_down, .chip--back_in_stock {{ background: var(--green-soft); color: var(--green); }}
.chip--new_listing {{ background: var(--blue-soft); color: var(--blue-dark); }}
.flag {{ font-size: 12px; font-weight: 700; padding: 3px 8px; border-radius: 6px; white-space: nowrap; }}
.flag--low {{ background: var(--amber-soft); color: var(--amber); }}
details {{ margin-top: 10px; }}
details summary {{ cursor: pointer; font-weight: 700; color: var(--blue); padding: 6px 0; }}
details table {{ margin-top: 6px; }}
svg {{ display: block; width: 100%; height: auto; }}
svg .bar {{ fill: var(--blue); }}
svg .axis {{ stroke: #c5cddb; }}
svg text {{ font-family: "Inter", sans-serif; }}
svg .val {{ font-size: 14px; font-weight: 700; text-anchor: middle; fill: var(--ink); }}
svg .lab {{ font-size: 13px; text-anchor: middle; fill: var(--muted); }}
svg .cat {{ font-size: 13px; text-anchor: end; fill: var(--ink); }}
svg .hval {{ font-size: 12.5px; font-weight: 700; fill: var(--ink); }}
svg .muted {{ fill: var(--muted); }}
.insights {{ margin: 14px 0 0; padding-left: 20px; display: grid; gap: 8px; }}
.log th {{ width: 130px; color: var(--muted); font-weight: 600; font-size: 13.5px; }}
.log td {{ font-size: 14px; overflow-wrap: anywhere; }}
.note {{ color: var(--muted); font-size: 13.5px; }}
footer {{ color: var(--muted); font-size: 13.5px; padding: 0 0 40px; }}
@media (max-width: 980px) {{ .kpis {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }} }}
@media (max-width: 820px) {{ .grid2 {{ grid-template-columns: minmax(0, 1fr); }} }}
@media (max-width: 620px) {{
  .wrap {{ padding: 0 16px; }}
  .kpis {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }}
  .kpi b {{ font-size: 25px; }}
  .card {{ padding: 18px 16px; }}
  .top {{ padding: 32px 0 84px; }}
}}
</style>
</head>
<body>
<header class="top">
  <div class="wrap">
    <span class="eyebrow">Web scraping sample · price and stock monitor</span>
    <h1>Competitor catalogue, {s.run_date:%-d %B %Y}</h1>
    <p>{_num(s.products)} products scraped politely from <a href="{config.BASE_URL}" style="color:#8fb0ff">Books to Scrape</a>, a sandbox shop built for scraping practice, standing in for a competitor's site. {compared}</p>
    <div class="downloads">
      <a class="btn btn--primary" href="{output_rel}/{escape(excel_name)}">Download the Excel workbook</a>
      <a class="btn btn--ghost" href="{output_rel}/products.csv">products.csv</a>
      <a class="btn btn--ghost" href="{output_rel}/changes.csv">changes.csv</a>
    </div>
  </div>
</header>
<main class="wrap">
  <section class="kpis" aria-label="Key numbers">
    <div class="kpi"><small>Products tracked</small><b>{_num(s.products)}</b><span>{s.categories} categories</span></div>
    <div class="kpi"><small>Price changes</small><b>{s.price_changes}</b><span>{price_note}</span></div>
    <div class="kpi"><small>Stock changes</small><b>{s.stock_changes}</b><span>{s.counts["back_in_stock"]} back in stock, {s.counts["sold_out"]} sold out</span></div>
    <div class="kpi"><small>New listings</small><b>{s.counts["new_listing"]}</b><span>{s.counts["removed_listing"]} removed</span></div>
    <div class="kpi"><small>Low stock</small><b>{s.low_stock}</b><span>{config.LOW_STOCK} or fewer copies left</span></div>
  </section>

  <section class="card">
    <h2>What changed since the last run</h2>
    <p class="sub">The biggest change of each kind. Prices in GBP, stock in copies.</p>
    <div class="scroll"><table class="changes">
      <thead>{HEAD}</thead>
      <tbody>{_change_rows(top)}</tbody>
    </table></div>
    {more}
  </section>

  <section class="grid2">
    <div class="card">
      <h2>How prices are spread</h2>
      <p class="sub">Products per price band. Median £{s.price_median:.2f}.</p>
      {_columns_svg(s.price_bands)}
    </div>
    <div class="card">
      <h2>Average price, ten biggest categories</h2>
      <p class="sub">Number of products in brackets{cats_note}.</p>
      {_hbars_svg(cats)}
    </div>
  </section>

  <section class="grid2">
    <div class="card">
      <h2>What the data says</h2>
      <ul class="insights">{"".join(f"<li>{note}</li>" for note in _insights(s))}</ul>
    </div>
    <div class="card">
      <h2>How it was collected</h2>
      <p class="sub">The site is built to be scraped and has no robots.txt; the scraper checks it anyway on every run.</p>
      <table class="log">{_log_rows(s)}</table>
    </div>
  </section>
</main>
<footer class="wrap">
  <p>Portfolio sample. Books to Scrape is a public practice site for web scraping; its prices and ratings are randomly assigned and have no real meaning. No personal data is collected. Built with Python (requests, Beautiful Soup, pandas, openpyxl).</p>
</footer>
</body>
</html>
"""


def write_html(summary: Summary, path: Path, excel_name: str, output_rel: str = "output") -> Path:
    path.write_text(render(summary, excel_name, output_rel), encoding="utf-8")
    return path
