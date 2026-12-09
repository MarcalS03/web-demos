/*
 * Irish retail dashboard.
 * Every number comes from data.js, which pipeline/build.py generates from the CSO tables.
 * This file only formats those numbers and draws them with Plotly.
 */
(function () {
  'use strict';

  var D = window.DASHBOARD_DATA;
  var COLOURS = {
    value: '#2952CC',
    volume: '#0F7A6C',
    compare: '#5C6675',
    up: '#0F7A6C',
    down: '#A35A00',
    selected: '#2952CC',
    seasonBar: '#9DB2EC',
    seasonPeak: '#1F3FA3',
    seasonLow: '#A35A00',
    ink: '#0F1B2D',
    muted: '#4A5568',
    grid: '#E3E8F0',
    shade: 'rgba(74, 85, 104, 0.08)'
  };
  var MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
    'September', 'October', 'November', 'December'];
  var GROUPS = [
    { kind: 'total', label: 'All retail' },
    { kind: 'sector', label: 'Sectors' },
    { kind: 'group', label: 'Groups of sectors' }
  ];
  var PLOT_CONFIG = { displayModeBar: false, responsive: true };

  var sectors = new Map(D.sectors.map(function (s) { return [s.code, s]; }));
  var ranked = D.sectors.filter(function (s) { return s.kind === 'sector'; });
  var state = { sector: D.default_sector, compare: '', view: 'sa' };
  var $ = function (id) { return document.getElementById(id); };

  // ---------- Formatting ----------

  function signed(x, digits) {
    var d = digits === undefined ? 1 : digits;
    var rounded = Number(Math.abs(x).toFixed(d));
    if (rounded === 0) return (0).toFixed(d) + '%';
    return (x > 0 ? '+' : '−') + rounded.toFixed(d) + '%';
  }

  function times(index) {
    return (index / 100).toFixed(1) + 'x';
  }

  function monthName(ym) {
    var parts = ym.split('-');
    return MONTHS[Number(parts[1]) - 1] + ' ' + parts[0];
  }

  function shortMonth(ym) {
    var parts = ym.split('-');
    return MONTHS[Number(parts[1]) - 1].slice(0, 3) + ' ' + parts[0];
  }

  function upDown(x, up, down) {
    return x >= 0 ? up : down;
  }

  function lowerFirst(text) {
    return text.charAt(0).toLowerCase() + text.slice(1);
  }

  function ordinal(n) {
    var s = ['th', 'st', 'nd', 'rd'];
    var v = n % 100;
    return n + (s[(v - 20) % 10] || s[v] || s[0]);
  }

  function dates(months) {
    return months.map(function (m) { return m + '-01'; });
  }

  function setValue(el, text, cls) {
    el.textContent = text;
    el.className = 'kpi__value' + (cls ? ' ' + cls : '');
  }

  // ---------- Shared chart layout ----------

  function baseLayout(extra) {
    var layout = {
      margin: { l: 44, r: 14, t: 10, b: 36 },
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)',
      font: { family: 'Inter, system-ui, sans-serif', size: 12, color: COLOURS.muted },
      hoverlabel: { bgcolor: '#FFFFFF', bordercolor: COLOURS.grid, font: { family: 'Inter, system-ui, sans-serif', color: COLOURS.ink } },
      showlegend: false,
      xaxis: { showgrid: false, linecolor: COLOURS.grid, ticks: 'outside', tickcolor: COLOURS.grid, fixedrange: true },
      yaxis: { gridcolor: COLOURS.grid, zeroline: false, fixedrange: true },
      dragmode: false
    };
    return Object.assign(layout, extra);
  }

  function narrow() {
    return window.matchMedia('(max-width: 640px)').matches;
  }

  // ---------- Controls ----------

  function fillSelect(select, withNone) {
    select.innerHTML = '';
    if (withNone) {
      select.appendChild(new Option('No comparison', ''));
    }
    GROUPS.forEach(function (group) {
      var optgroup = document.createElement('optgroup');
      optgroup.label = group.label;
      D.sectors.filter(function (s) { return s.kind === group.kind; }).forEach(function (s) {
        var option = new Option(s.name, s.code);
        option.title = 'CSO: ' + s.cso_name;
        optgroup.appendChild(option);
      });
      select.appendChild(optgroup);
    });
  }

  function readUrl() {
    var params = new URLSearchParams(window.location.search);
    if (sectors.has(params.get('sector'))) state.sector = params.get('sector');
    if (sectors.has(params.get('compare'))) state.compare = params.get('compare');
    if (params.get('view') === 'raw') state.view = 'raw';
    if (state.compare === state.sector) state.compare = '';
  }

  function writeUrl() {
    var params = new URLSearchParams();
    if (state.sector !== D.default_sector) params.set('sector', state.sector);
    if (state.compare) params.set('compare', state.compare);
    if (state.view !== 'sa') params.set('view', state.view);
    var query = params.toString();
    window.history.replaceState(null, '', window.location.pathname + (query ? '?' + query : ''));
  }

  function syncControls() {
    $('sector').value = state.sector;
    $('compare').value = state.compare;
    document.querySelector('input[name="view"][value="' + state.view + '"]').checked = true;
  }

  // ---------- Static text ----------

  function renderStatic() {
    var first = D.months[0];
    var last = D.months[D.months.length - 1];
    var table = D.source.tables[0];
    var updated = new Date(table.cso_updated).toLocaleDateString('en-IE', { day: 'numeric', month: 'long', year: 'numeric' });

    var label = narrow() ? shortMonth : monthName;
    $('period').textContent = 'Irish retail · ' + label(first) + ' to ' + label(last);
    document.querySelectorAll('[data-base-year]').forEach(function (el) { el.textContent = D.base_year; });
    $('season-note').textContent = D.season_note;
    $('about-season-years').textContent = D.season_years[0] + '-' + D.season_years[1];

    var source = $('source-line');
    source.innerHTML = '';
    source.append('Source: CSO Retail Sales Index (RSM08) and online sales share (RSM07), updated ' + updated + '. ');
    var licence = document.createElement('a');
    licence.href = D.source.licence_url;
    licence.target = '_blank';
    licence.rel = 'noopener noreferrer';
    licence.textContent = 'CC BY 4.0';
    source.append(licence);

    var about = $('about-source');
    about.innerHTML = '';
    about.append(D.source.publisher + ': ');
    D.source.tables.forEach(function (t, i) {
      var link = document.createElement('a');
      link.href = t.page;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.textContent = t.code + ' ' + t.title;
      about.append(link);
      about.append(i < D.source.tables.length - 1 ? ' and ' : '');
    });
    about.append(', CSO update of ' + updated + '. Licensed under ');
    var lic = document.createElement('a');
    lic.href = D.source.licence_url;
    lic.target = '_blank';
    lic.rel = 'noopener noreferrer';
    lic.textContent = D.source.licence;
    about.append(lic, '. The figures here are rebased and summarised by this analysis.');

    var list = $('findings');
    list.innerHTML = '';
    D.findings.forEach(function (f) {
      var li = document.createElement('li');
      li.className = 'finding';
      var h = document.createElement('h3');
      h.textContent = f.title;
      var p = document.createElement('p');
      p.textContent = f.text;
      li.append(h, p);
      list.appendChild(li);
    });
  }

  // ---------- KPI tiles ----------

  function renderKpis(s) {
    var k = s.kpi;
    var last = D.months[D.months.length - 1];
    setValue($('kpi-value'), signed(k.value_vs_base), upDown(k.value_vs_base, 'is-up', 'is-down'));
    $('kpi-value-note').textContent = 'what goes through the till, ' + monthName(last) + ' vs ' + D.base_year + ' average';
    setValue($('kpi-volume'), signed(k.volume_vs_base), upDown(k.volume_vs_base, 'is-up', 'is-down'));
    $('kpi-volume-note').textContent = 'goods actually sold, after price rises';

    $('kpi-ytd-label').textContent = D.ytd.year + ' so far vs ' + (D.ytd.year - 1);
    setValue($('kpi-ytd'), signed(k.ytd_volume), upDown(k.ytd_volume, 'is-up', 'is-down'));
    $('kpi-ytd-note').textContent = 'sales volume, January to ' + MONTHS[D.ytd.through_month - 1] + ', same months';

    var o = s.online_summary;
    if (o) {
      setValue($('kpi-online'), o.latest.toFixed(1) + '%', '');
      $('kpi-online-note').textContent = 'of turnover in ' + monthName(o.latest_month) +
        (o.avg_2019 !== null ? ' (' + o.avg_2019.toFixed(1) + '% in 2019)' : '');
    } else {
      setValue($('kpi-online'), 'Not published', 'is-none');
      $('kpi-online-note').textContent = 'the CSO does not report online sales for this sector';
    }

    var note = $('sector-note');
    note.hidden = !s.note;
    note.textContent = s.note || '';
  }

  // ---------- Chart 1: value vs volume ----------

  function renderTrend(s, c) {
    var sa = state.view === 'sa';
    var x = dates(D.months);
    var value = sa ? s.value_sa : s.value_raw;
    var volume = sa ? s.volume_sa : s.volume_raw;
    var k = s.kpi;
    var hover = '%{x|%b %Y}: %{y:.1f}<extra>%{fullData.name}</extra>';
    var traces = [
      { x: x, y: value, name: 'Value (€ through the till)', type: 'scatter', mode: 'lines', line: { color: COLOURS.value, width: 2.6 }, hovertemplate: hover },
      { x: x, y: volume, name: 'Volume (goods sold)', type: 'scatter', mode: 'lines', line: { color: COLOURS.volume, width: 2.6 }, hovertemplate: hover }
    ];
    if (c) {
      traces.push({ x: x, y: sa ? c.volume_sa : c.volume_raw, name: c.name + ': volume', type: 'scatter', mode: 'lines', line: { color: COLOURS.compare, width: 2, dash: 'dot' }, hovertemplate: hover });
    }

    var lastX = x[x.length - 1];
    var lastValue = value[value.length - 1];
    var lastVolume = volume[volume.length - 1];
    var shapes = [
      { type: 'rect', xref: 'x', yref: 'paper', x0: '2021-01-01', x1: '2021-05-17', y0: 0, y1: 1, fillcolor: COLOURS.shade, line: { width: 0 }, layer: 'below' },
      { type: 'line', xref: 'paper', x0: 0, x1: 1, y0: 100, y1: 100, line: { color: '#9AA6B8', width: 1, dash: 'dash' }, layer: 'below' }
    ];
    var annotations = [
      // Left-aligned to the band's start so the note never spills over the y-axis tick labels.
      { xref: 'x', yref: 'paper', x: '2021-01-01', y: 1, xanchor: 'left', yanchor: 'top', xshift: 4, align: 'left', text: 'Covid shop<br>closures', showarrow: false, font: { size: 11, color: COLOURS.muted } }
    ];
    var gap = Math.abs(lastValue - lastVolume);
    if (sa && gap >= 1.5) {
      var shown = value.concat(volume).filter(function (v) { return v !== null; });
      var span = Math.max.apply(null, shown) - Math.min.apply(null, shown);
      // A wide gap has room for the label inside it; a narrow one gets it above the top line.
      var inside = gap / span > 0.2;
      shapes.push({ type: 'line', x0: lastX, x1: lastX, y0: lastVolume, y1: lastValue, line: { color: COLOURS.down, width: 2 } });
      annotations.push({
        x: lastX, y: inside ? (lastValue + lastVolume) / 2 : Math.max(lastValue, lastVolume),
        xanchor: 'right', yanchor: inside ? 'middle' : 'bottom', xshift: inside ? -6 : 0, yshift: inside ? 0 : 4,
        showarrow: false, bgcolor: inside ? 'rgba(255,255,255,0.9)' : 'rgba(0,0,0,0)',
        text: '<b>gap = prices ' + signed(k.price_effect, 0) + '</b>', font: { size: 12, color: COLOURS.down }
      });
    }

    var legend = { orientation: 'h', x: 0, y: 1.0, yanchor: 'bottom', font: { size: 12, color: COLOURS.ink } };
    Plotly.react('trend-chart', traces, baseLayout({
      showlegend: true,
      legend: legend,
      margin: { l: 40, r: 14, t: 34, b: 30 },
      shapes: shapes,
      annotations: annotations,
      xaxis: Object.assign(baseLayout().xaxis, { type: 'date', tickformat: '%Y', dtick: 'M12', range: [x[0], lastX] }),
      hovermode: 'x unified'
    }), PLOT_CONFIG);

    $('trend-title').textContent = 'Takings ' + upDown(k.value_vs_base, 'up ', 'down ') + Math.abs(k.value_vs_base).toFixed(0) +
      '%, goods sold ' + upDown(k.volume_vs_base, 'up ', 'down ') + Math.abs(k.volume_vs_base).toFixed(0) + '% since ' + D.base_year;
    $('trend-sub').textContent = sa
      ? 'Seasonally adjusted index, ' + D.base_year + ' average = 100. The gap between the lines is price rises.'
      : 'Unadjusted index, ' + D.base_year + ' average = 100. Shows the real monthly ups and downs.';
  }

  // ---------- Chart 2: seasonality ----------

  function renderSeason(s, c) {
    var season = s.season;
    var peak = season.indexOf(Math.max.apply(null, season));
    var low = season.indexOf(Math.min.apply(null, season));
    var x = MONTHS.map(function (_, i) { return i + 1; });
    var ticks = MONTHS.map(function (m) { return narrow() ? m.charAt(0) : m.slice(0, 3); });
    var colours = season.map(function (_, i) {
      return i === peak ? COLOURS.seasonPeak : i === low ? COLOURS.seasonLow : COLOURS.seasonBar;
    });
    var traces = [{
      x: x, y: season, type: 'bar', name: s.name, marker: { color: colours }, showlegend: false,
      // With a comparison line on top, the bar labels would collide with its markers.
      text: c ? null : season.map(function (v) { return Math.round(v); }), textposition: 'inside', insidetextanchor: 'end',
      textangle: 0, constraintext: 'none',
      textfont: { size: narrow() ? 9 : 11, color: season.map(function (_, i) { return i === peak || i === low ? '#FFFFFF' : COLOURS.ink; }) },
      customdata: MONTHS, hovertemplate: '%{customdata}: %{y:.0f}<extra>' + s.name + '</extra>'
    }];
    if (c) {
      traces.push({
        x: x, y: c.season, type: 'scatter', mode: 'lines+markers', name: 'Compared with: ' + c.name,
        line: { color: COLOURS.compare, width: 1.6, dash: 'dot' }, marker: { symbol: 'diamond', size: 7, color: COLOURS.compare },
        customdata: MONTHS, hovertemplate: '%{customdata}: %{y:.0f}<extra>' + c.name + '</extra>'
      });
    }
    var top = Math.max(Math.max.apply(null, season), c ? Math.max.apply(null, c.season) : 0);
    Plotly.react('season-chart', traces, baseLayout({
      margin: { l: 34, r: 6, t: 14, b: 28 },
      bargap: 0.25,
      xaxis: Object.assign(baseLayout().xaxis, { tickvals: x, ticktext: ticks, tickangle: 0, ticks: '' }),
      yaxis: Object.assign(baseLayout().yaxis, { range: [0, top * 1.06], tickvals: [0, 50, 100, 150, 200] }),
      shapes: [{ type: 'line', xref: 'paper', x0: 0, x1: 1, y0: 100, y1: 100, line: { color: COLOURS.ink, width: 1, dash: 'dash' }, layer: 'below' }],
      showlegend: Boolean(c),
      legend: { orientation: 'h', x: 0, y: 1.02, yanchor: 'bottom', font: { size: 11, color: COLOURS.ink } },
      hovermode: 'closest'
    }), PLOT_CONFIG);

    $('season-title').textContent = MONTHS[peak] + ' is the busiest month: ' + times(season[peak]) + ' a typical month';
    $('season-sub').textContent = 'Sales volume by month, ' + D.season_years[0] + '-' + D.season_years[1] +
      ' average, typical month = 100. Quietest: ' + MONTHS[low] + ' (' + times(season[low]) + ').';
  }

  // ---------- Chart 3: winners and losers ----------

  function renderRank(s, c) {
    var rows = ranked.slice();
    [s, c].forEach(function (extra) {
      if (extra && extra.kind !== 'sector') rows.push(extra);
    });
    rows.sort(function (a, b) { return a.kpi.change_since_base - b.kpi.change_since_base; });

    var names = rows.map(function (r) {
      var name = r.name;
      if (narrow() && name.length > 22) name = name.slice(0, 21).trim() + '…';
      return r.code === s.code ? '<b>' + name + '</b>' : name;
    });
    var values = rows.map(function (r) { return r.kpi.change_since_base; });
    var colours = rows.map(function (r) {
      if (r.code === s.code) return COLOURS.selected;
      if (c && r.code === c.code) return COLOURS.compare;
      return r.kpi.change_since_base >= 0 ? COLOURS.up : COLOURS.down;
    });
    var years = D.change_years;
    var lo = Math.min(0, Math.min.apply(null, values));
    var hi = Math.max(0, Math.max.apply(null, values));
    var span = hi - lo;
    var padRight = span * (narrow() ? 0.34 : 0.14);
    var padLeft = lo < 0 ? span * (narrow() ? 0.5 : 0.16) : 0;
    Plotly.react('rank-chart', [{
      type: 'bar', orientation: 'h', x: values, y: names, marker: { color: colours },
      customdata: rows.map(function (r) { return [r.code, r.name]; }),
      text: values.map(function (v) { return signed(v); }), textposition: 'outside', cliponaxis: false,
      textfont: { size: 11, color: COLOURS.ink },
      hovertemplate: '%{customdata[1]}: %{text}<extra></extra>'
    }], baseLayout({
      margin: { l: 10, r: 10, t: 6, b: 30 },
      bargap: 0.28,
      xaxis: Object.assign(baseLayout().xaxis, { range: [lo - padLeft, hi + padRight], ticksuffix: '%', zeroline: true, zerolinecolor: COLOURS.muted, zerolinewidth: 1, showgrid: true, gridcolor: COLOURS.grid }),
      yaxis: { automargin: true, fixedrange: true, tickfont: { size: narrow() ? 11 : 12, color: COLOURS.ink }, ticks: '', showgrid: false },
      hovermode: 'closest'
    }), PLOT_CONFIG);

    var change = signed(s.kpi.change_since_base);
    var title = s.name + ': ' + change + ' by volume';
    if (s.kind === 'sector') {
      var position = ranked.slice().sort(function (a, b) { return b.kpi.change_since_base - a.kpi.change_since_base; })
        .findIndex(function (r) { return r.code === s.code; }) + 1;
      title += ', ' + ordinal(position) + ' of ' + ranked.length + ' sectors';
    }
    $('rank-title').textContent = title;
    $('rank-sub').textContent = 'Change in average monthly sales volume, ' + years[1] + ' vs ' + years[0] +
      '. Click a bar to select that sector.';
  }

  // ---------- Chart 4: online share ----------

  function renderOnline(s, c) {
    var plot = $('online-chart');
    var empty = $('online-empty');
    var o = s.online_summary;
    if (!s.online) {
      Plotly.purge(plot);
      plot.hidden = true;
      empty.hidden = false;
      $('online-title').textContent = 'No online figure for ' + lowerFirst(s.name);
      $('online-sub').textContent = '% of turnover from online sales';
      return;
    }
    plot.hidden = false;
    empty.hidden = true;
    var x = dates(D.online_months);
    var hover = '%{x|%b %Y}: %{y:.1f}%<extra>%{fullData.name}</extra>';
    // Covid closures of non-essential shops ran, on and off, from March 2020 to May 2021.
    var inLockdown = o.peak_month >= '2020-03' && o.peak_month <= '2021-05';
    var nearEnd = D.online_months.indexOf(o.peak_month) > D.online_months.length * 0.7;
    var traces = [{ x: x, y: s.online, name: s.name, type: 'scatter', mode: 'lines', line: { color: COLOURS.value, width: 2.4 }, hovertemplate: hover }];
    if (c && c.online) {
      traces.push({ x: x, y: c.online, name: c.name, type: 'scatter', mode: 'lines', line: { color: COLOURS.compare, width: 1.8, dash: 'dot' }, hovertemplate: hover });
    }
    Plotly.react(plot, traces, baseLayout({
      margin: { l: 40, r: 10, t: 14, b: 30 },
      yaxis: Object.assign(baseLayout().yaxis, { ticksuffix: '%', rangemode: 'tozero' }),
      xaxis: Object.assign(baseLayout().xaxis, { type: 'date', tickformat: '%Y', dtick: 'M12', range: [x[0], x[x.length - 1]] }),
      annotations: [{
        x: o.peak_month + '-01', y: o.peak, text: (inLockdown ? 'Lockdown peak' : 'Peak') + '<br>' + o.peak.toFixed(1) + '%, ' + shortMonth(o.peak_month),
        showarrow: true, arrowhead: 0, arrowcolor: COLOURS.muted, ax: nearEnd ? -46 : 46, ay: 4,
        xanchor: nearEnd ? 'right' : 'left', align: nearEnd ? 'right' : 'left',
        font: { size: 11, color: COLOURS.muted }
      }],
      showlegend: Boolean(c && c.online),
      legend: { orientation: 'h', x: 0, y: 1.02, yanchor: 'bottom', font: { size: 11, color: COLOURS.ink } },
      hovermode: 'x unified'
    }), PLOT_CONFIG);

    $('online-title').textContent = o.latest.toFixed(1) + '% of sales online now' +
      (o.avg_2019 !== null ? ', vs ' + o.avg_2019.toFixed(1) + '% in 2019' : '');
    $('online-sub').textContent = '% of turnover from online sales, ' + monthName(D.online_months[0]) + ' to ' +
      monthName(D.online_months[D.online_months.length - 1]) + '. Irish-registered retailers only.';
  }

  // ---------- Wiring ----------

  function render() {
    var s = sectors.get(state.sector);
    var c = state.compare ? sectors.get(state.compare) : null;
    renderKpis(s);
    renderTrend(s, c);
    renderSeason(s, c);
    renderRank(s, c);
    renderOnline(s, c);
    writeUrl();
  }

  function init() {
    fillSelect($('sector'), false);
    fillSelect($('compare'), true);
    readUrl();
    syncControls();
    renderStatic();

    $('sector').addEventListener('change', function (e) {
      state.sector = e.target.value;
      if (state.compare === state.sector) state.compare = '';
      syncControls();
      render();
    });
    $('compare').addEventListener('change', function (e) {
      state.compare = e.target.value === state.sector ? '' : e.target.value;
      syncControls();
      render();
    });
    document.querySelectorAll('input[name="view"]').forEach(function (input) {
      input.addEventListener('change', function (e) {
        state.view = e.target.value;
        render();
      });
    });

    render();
    $('rank-chart').on('plotly_click', function (event) {
      var code = event.points[0].customdata[0];
      if (code === state.sector) return;
      state.sector = code;
      if (state.compare === code) state.compare = '';
      syncControls();
      render();
    });

    var lastNarrow = narrow();
    window.addEventListener('resize', function () {
      if (narrow() !== lastNarrow) {
        lastNarrow = narrow();
        render();
      }
    });
  }

  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(init);
  } else {
    init();
  }
})();
