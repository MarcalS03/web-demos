/* Draws the web preview of the dashboard from window.SALES_DATA (written by build.py). */
(function () {
  "use strict";

  const D = window.SALES_DATA;
  const C = { sea: "#2f5d55", seaDark: "#234842", coral: "#b4472f", ink: "#1d2b2a", soft: "#46524f", grid: "#e3e6e8", line: "#ddd4c4" };
  const $ = (id) => document.getElementById(id);
  const eur = (v, digits = 0) => "€" + v.toLocaleString("en-IE", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  const pct = (v, digits = 0) => (v * 100).toFixed(digits) + "%";
  const signed = (v) => (v > 0 ? "+" : "") + (v * 100).toFixed(1) + "%";
  const el = (tag, props = {}, children = []) => {
    const node = Object.assign(document.createElement(tag), props);
    for (const child of [].concat(children)) node.append(child);
    return node;
  };
  const text = (tag, value, props = {}) => el(tag, Object.assign({ textContent: value }, props));
  const indexOfMax = (values) => values.indexOf(Math.max(...values));

  // ---------- Header and KPIs ----------
  const k = D.kpis;
  const dateLabel = (iso, withYear) => new Date(iso + "T12:00:00").toLocaleDateString("en-IE",
    withYear ? { day: "numeric", month: "short", year: "numeric" } : { day: "numeric", month: "short" });
  const rawRows = D.cleaning.log.find(([step]) => step === "Raw rows read")[1];
  const cleanRows = D.cleaning.log.find(([step]) => step === "Clean rows")[1];
  $("inside-rows").textContent = Math.round(cleanRows / 1000) + "k";
  $("dash-sub").textContent = `Fictional business, synthetic data · ${dateLabel(k.first_day)} - ${dateLabel(k.last_day, true)} · ` +
    `${k.trading_days} trading days · cleaned from 12 till exports (${rawRows.toLocaleString("en-IE")} raw rows)`;

  const m = D.monthly;
  const best = indexOfMax(m.net_sales);
  const w = D.weekday;
  const busiest = indexOfMax(w.net_sales);
  const h = D.hourly;
  const peak = indexOfMax(h.orders);
  const peakHour = parseInt(h.hour[peak], 10);
  const pad = (n) => String(n).padStart(2, "0");
  const kpis = [
    ["Net sales", eur(k.net_sales), `after ${eur(k.refunds)} of refunds`],
    ["Orders", k.orders.toLocaleString("en-IE"), `${Math.round(k.orders_per_day)} a day on average`],
    ["Average order", eur(k.aov, 2), `${k.items_per_order.toFixed(1)} items per order`],
    ["Best month", m.month[best], `${eur(m.net_sales[best])}` + (m.mom_change[best] == null ? "" : `, ${(m.mom_change[best] > 0 ? "+" : "") + pct(m.mom_change[best])} on ${m.month[best - 1]}`)],
    ["Busiest day", w.day[busiest], `${pct(w.share_of_sales[busiest])} of the year's sales`],
    ["Peak hour", `${pad(peakHour)}:00-${pad(peakHour + 1)}:00`, `${pct(h.share_of_orders[peak])} of all orders`],
  ];
  for (const [label, value, note] of kpis) {
    $("kpis").append(el("div", { className: "kpi" }, [text("small", label), text("b", value, { title: value }), text("span", note)]));
  }

  // ---------- Charts ----------
  const font = { family: "Figtree, system-ui, sans-serif", size: 12, color: C.soft };
  const base = (extra) => Object.assign({
    font, margin: { l: 56, r: 16, t: 8, b: 36 }, paper_bgcolor: "#fff", plot_bgcolor: "#fff",
    showlegend: false, bargap: 0.3, hoverlabel: { font: { family: font.family } },
    xaxis: { fixedrange: true, linecolor: C.line, tickfont: { size: 12 } },
    yaxis: { fixedrange: true, gridcolor: C.grid, zeroline: false, tickfont: { size: 11 } },
  }, extra);
  const config = { displayModeBar: false, responsive: true };
  const colours = (n, highlight) => Array.from({ length: n }, (_, i) => (i === highlight ? C.coral : C.sea));
  const draw = (id, traces, layout, label) => {
    $(id).setAttribute("aria-label", label);
    if (window.Plotly) window.Plotly.newPlot(id, traces, base(layout), config);
    else $(id).append(text("p", "Charts need JavaScript and a connection to load the chart library.", { className: "quality" }));
  };

  // Percentage ticks every 10 points, with a sign on rises and a plain 0%.
  function percentTicks(series) {
    const known = series.filter((v) => v != null);
    const lo = Math.floor(Math.min(0, ...known) * 10) / 10;
    const hi = Math.ceil(Math.max(0, ...known) * 10) / 10;
    const tickvals = [];
    for (let v = lo; v <= hi + 1e-9; v += 0.1) tickvals.push(Math.round(v * 10) / 10);
    return { range: [lo - 0.02, hi + 0.02], tickvals, ticktext: tickvals.map((v) => (v > 0 ? "+" : v < 0 ? "-" : "") + Math.abs(Math.round(v * 100)) + "%") };
  }
  const short = m.month.map((name) => name.slice(0, 3));
  draw("chart-month", [
    { type: "bar", x: short, y: m.net_sales, marker: { color: colours(12, best) }, name: "Net sales",
      hovertemplate: "%{customdata}<br>Net sales: €%{y:,.0f}<extra></extra>", customdata: m.month },
    { type: "scatter", mode: "lines+markers", x: short, y: m.mom_change, yaxis: "y2", name: "Change on previous month",
      line: { color: C.ink, width: 2 }, marker: { color: C.ink, size: 7 }, connectgaps: false,
      hovertemplate: "Change on previous month: %{y:+.1%}<extra></extra>" },
  ], {
    margin: { l: 62, r: 50, t: 8, b: 30 },
    yaxis: { fixedrange: true, gridcolor: C.grid, zeroline: false, tickprefix: "€", tickformat: ",.0f", rangemode: "tozero" },
    yaxis2: Object.assign({ overlaying: "y", side: "right", fixedrange: true, showgrid: false, zeroline: false }, percentTicks(m.mom_change)),
  }, `Column chart of net sales by month. ${m.month[best]} is the best month at ${eur(m.net_sales[best])}; ${m.month[indexOfMax(m.net_sales.map((v) => -v))]} is the lowest.`);

  const cat = D.categories;
  draw("chart-menu", [{
    type: "bar", orientation: "h", y: cat.menu, x: cat.net_sales, marker: { color: C.sea },
    text: cat.net_sales.map((v) => eur(v)), textposition: "outside", cliponaxis: false,
    constraintext: "none", textfont: { size: 11, color: C.ink },
    hovertemplate: "%{y}: €%{x:,.0f}<extra></extra>",
  }], {
    margin: { l: 100, r: 70, t: 8, b: 10 },
    xaxis: { visible: false, fixedrange: true, range: [0, Math.max(...cat.net_sales) * 1.05] },
    yaxis: { autorange: "reversed", fixedrange: true, tickfont: { size: 12 }, ticksuffix: "  " },
  }, "Bar chart of net sales by menu: " + cat.menu.map((name, i) => `${name} ${eur(cat.net_sales[i])}`).join(", ") + ".");

  const p = D.products;
  const top = 10;
  draw("chart-products", [{
    type: "bar", orientation: "h", y: p.item.slice(0, top), x: p.net_sales.slice(0, top), marker: { color: colours(top, 0) },
    text: p.net_sales.slice(0, top).map((v) => eur(v)), textposition: "outside", cliponaxis: false,
    constraintext: "none", textfont: { size: 11, color: C.ink },
    customdata: p.qty.slice(0, top), hovertemplate: "%{y}<br>Net sales: €%{x:,.0f}<br>Sold: %{customdata:,}<extra></extra>",
  }], {
    margin: { l: 168, r: 64, t: 4, b: 10 }, bargap: 0.25,
    xaxis: { visible: false, fixedrange: true, range: [0, p.net_sales[0] * 1.05] },
    yaxis: { autorange: "reversed", fixedrange: true, tickfont: { size: 11.5 }, ticksuffix: "  " },
  }, "Bar chart of the top 10 products by net sales, led by " + p.item[0] + ".");

  draw("chart-weekday", [{
    type: "bar", x: w.day.map((d) => d.slice(0, 3)), y: w.avg_sales_per_day, marker: { color: colours(7, busiest) },
    text: w.avg_sales_per_day.map((v) => eur(v)), textposition: "outside", cliponaxis: false, customdata: w.day,
    constraintext: "none", textfont: { size: 11, color: C.ink },
    hovertemplate: "%{customdata}: €%{y:,.0f} a day<extra></extra>",
  }], {
    margin: { l: 56, r: 10, t: 22, b: 30 },
    yaxis: { fixedrange: true, gridcolor: C.grid, zeroline: false, tickprefix: "€", tickformat: ",.0f" },
  }, "Column chart of average sales per trading day: " + w.day.map((d, i) => `${d} ${eur(w.avg_sales_per_day[i])}`).join(", ") + ".");

  draw("chart-hour", [{
    type: "bar", x: h.hour.map((x) => String(parseInt(x, 10))), y: h.orders, marker: { color: colours(h.hour.length, peak) },
    customdata: h.hour, hovertemplate: "%{customdata}: %{y:,} orders<extra></extra>",
  }], {
    margin: { l: 48, r: 8, t: 8, b: 46 }, bargap: 0.18,
    xaxis: { type: "category", fixedrange: true, linecolor: C.line, tickangle: 0, tickfont: { size: 11 },
      title: { text: "Hour the bill was paid (8 = 08:00-08:59)", font: { size: 11, color: C.soft }, standoff: 6 } },
    yaxis: { fixedrange: true, gridcolor: C.grid, zeroline: false, tickformat: "," },
  }, `Column chart of orders by hour of the day. The busiest hour is ${h.hour[peak]}.`);

  // ---------- Heat map (same colour scale as the workbook's conditional formatting) ----------
  const hm = D.heatmap;
  const values = hm.values.flat();
  const max = Math.max(...values);
  const sorted = [...values].sort((a, b) => a - b);
  const median = sorted[Math.floor(sorted.length / 2)];
  const mix = (a, b, t) => {
    const pa = a.match(/\w\w/g).map((x) => parseInt(x, 16));
    const pb = b.match(/\w\w/g).map((x) => parseInt(x, 16));
    return "#" + pa.map((v, i) => Math.round(v + (pb[i] - v) * t).toString(16).padStart(2, "0")).join("");
  };
  const shade = (v) => (v <= median ? mix("f4f6f5", "9dbbb3", median ? v / median : 0) : mix("9dbbb3", "2f5d55", (v - median) / (max - median)));
  const head = el("tr", {}, [el("th")].concat(hm.hours.map((hour) => text("th", hour, { scope: "col" }))));
  const heat = $("heat");
  heat.append(el("thead", {}, head));
  const body = el("tbody");
  hm.days.forEach((day, i) => {
    const row = el("tr", {}, text("th", day.slice(0, 3), { scope: "row", title: day }));
    hm.values[i].forEach((v, j) => {
      const cell = text("td", v ? v.toFixed(1) : "·", { title: `${day} ${hm.hours[j]}: ${v ? v.toFixed(1) + " orders an hour" : "closed"}` });
      cell.style.background = shade(v);
      if (v >= max * 0.62) cell.className = "hot";
      row.append(cell);
    });
    body.append(row);
  });
  heat.append(body);
  heat.setAttribute("aria-label", "Average orders per hour by weekday and hour");

  const dp = D.dayparts;
  const rows = [
    ["Services in the year", (x) => x.services.toLocaleString("en-IE")],
    ["Net sales", (x) => eur(x.net_sales)],
    ["Share of sales", (x) => pct(x.share_of_sales)],
    ["Sales per service", (x) => eur(x.sales_per_service), true],
    ["Average bill", (x) => eur(x.aov, 2)],
  ];
  const split = $("split");
  split.append(el("thead", {}, el("tr", {}, [el("th"), text("th", "Daytime", { scope: "col" }), text("th", "Supper", { scope: "col" })])));
  const sbody = el("tbody");
  for (const [label, fmt, strong] of rows) {
    sbody.append(el("tr", { className: strong ? "strong" : "" }, [text("td", label), text("td", fmt(dp.Daytime)), text("td", fmt(dp.Supper))]));
  }
  split.append(sbody);

  // ---------- Findings and data quality ----------
  for (const f of D.findings) $("findings").append(el("li", {}, el("p", {}, [text("b", f.title + ". "), f.detail])));
  $("quality").textContent = `Data quality: ${rawRows.toLocaleString("en-IE")} raw rows from two tills became ` +
    `${cleanRows.toLocaleString("en-IE")} clean sales lines. Summing the raw files as received would overstate the year by ` +
    `${eur(D.cleaning.impact.overstated_by)}. Every fix is listed in the workbook's Cleaning log sheet.`;

  // ---------- Before: raw lines ----------
  const raw = $("raw");
  raw.append(el("thead", {}, el("tr", {}, ["File", "Line", "Receipt", "Date", "Time", "Item", "Qty", "Price", "Total", "Payment", "Problem"]
    .map((name) => text("th", name, { scope: "col" })))));
  const rbody = el("tbody");
  const visible = (cell) => {
    // Make leading, trailing and doubled spaces visible, since they are the problem.
    if (!/^\s|\s$|\s\s/.test(cell)) return cell;
    return text("span", `"${cell}"`, { className: "ws", title: "Extra spaces" });
  };
  for (const r of D.cleaning.raw_sample) {
    const cells = r.cells.every((c) => !c.trim()) ? r.cells.map(() => "") : r.cells;
    rbody.append(el("tr", {}, [text("td", r.file.replace("saltmarsh-till-", "").replace(".csv", "")), text("td", r.line)]
      .concat(cells.map((c) => el("td", { className: "cell" }, visible(c))))
      .concat(text("td", r.issues.join(", "), { className: "issue" }))));
  }
  raw.append(rbody);

  const log = $("log");
  for (const [step, n] of D.cleaning.log) {
    log.append(el("tr", { className: step === "Clean rows" ? "total" : "" }, [text("td", step), text("td", n.toLocaleString("en-IE"))]));
  }
})();
