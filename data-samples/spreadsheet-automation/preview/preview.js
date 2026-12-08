// Web preview of the Tidewell job tracker.
//
// The figures are worked out by the sample's own Apps Script files (Config.gs, Tidy.gs,
// Summary.gs), fetched and run here in the browser. The tests check those files against the
// Python build, and the Python build against the workbook's Excel formulas, so this page shows
// what the workbook shows. The formula bar shows each cell's real formula from the workbook.
(function () {
  'use strict';

  const DATA = window.TRACKER_DATA;
  const GS_FILES = ['Config.gs', 'Tidy.gs', 'Summary.gs'];
  const COLS = 'ABCDEFGHIJ'.split('');
  const JOB_COLS = 'ABCDEFGHIJKLMNOPQR'.split('');
  const JOB_HEADERS = ['Job no', 'Date', 'Customer', 'Town', 'Engineer', 'Job type', 'Hours', 'Materials €', 'Status',
    'Invoiced', 'Paid', 'Week of', 'Net €', 'VAT €', 'Total €', 'Due', 'Days overdue', 'Payment'];
  const FIRST_JOB_ROW = 5;

  const eur0 = new Intl.NumberFormat('en-IE', { style: 'currency', currency: 'EUR', maximumFractionDigits: 0, minimumFractionDigits: 0 });
  const eur2 = new Intl.NumberFormat('en-IE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const hrs = new Intl.NumberFormat('en-IE', { minimumFractionDigits: 1, maximumFractionDigits: 2 });
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

  const day = (iso) => {
    if (!iso) return null;
    const [y, m, d] = iso.split('-').map(Number);
    return new Date(y, m - 1, d);
  };
  const isoOf = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const ddmmyyyy = (d) => (d ? `${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}/${d.getFullYear()}` : '');
  const longDay = (d) => `${DAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
  const shortDay = (d) => `${d.getDate()} ${MONTHS[d.getMonth()]}`;
  const dayMonthYear = (d) => `${shortDay(d)} ${d.getFullYear()}`;
  const el = (tag, attrs = {}, ...children) => {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === 'class') node.className = v;
      else if (k === 'dataset') Object.assign(node.dataset, v);
      else node.setAttribute(k, v);
    }
    node.append(...children.filter((c) => c !== null && c !== undefined));
    return node;
  };

  const jobs = DATA.jobs.map((j) => ({ ...j, date: day(j.date), invoiced: day(j.invoiced), paid: day(j.paid) }));
  const today = day(DATA.today);
  const state = { week: '2026-11-30', filter: 'action' };
  let gs = null;

  async function loadAppsScript() {
    const texts = await Promise.all(GS_FILES.map(async (f) => {
      const res = await fetch(`apps-script/${f}`);
      if (!res.ok) throw new Error(`${f}: HTTP ${res.status}`);
      return res.text();
    }));
    const code = texts.join('\n');
    const names = [...code.matchAll(/^(?:function|const)\s+([A-Za-z_$][\w$]*)/gm)].map((m) => m[1]);
    // The .gs files only define functions and constants; Google services are never called here.
    return new Function(`${code}\nreturn { ${names.join(', ')} };`)(); // eslint-disable-line no-new-func
  }

  // ---------------------------------------------------------------------------
  // Weekly report
  // ---------------------------------------------------------------------------

  function showFormula(cellRef, formula, cellEl, barCell, barFormula) {
    barCell.closest('.sheet').querySelectorAll('.is-selected').forEach((n) => n.classList.remove('is-selected'));
    if (cellEl) cellEl.classList.add('is-selected');
    barCell.textContent = cellRef;
    barFormula.textContent = formula || '';
  }

  function reportFormula(ref) {
    showFormula(ref, DATA.formulas.report[ref], document.querySelector(`[data-cell="${ref}"]`),
      document.getElementById('fbar-cell'), document.getElementById('fbar-formula'));
  }

  function renderReport() {
    const s = gs.summariseWeek(jobs, day(state.week), today, DATA.prices, DATA.settings, DATA.engineers);
    const k = s.kpis;
    const cells = {};
    const put = (ref, value, cls = '', opts = {}) => { cells[ref] = { value, cls, ...opts }; };

    put('B1', 'Tidewell Plumbing & Heating · weekly report', 'title', { span: 9 });
    put('B2', 'Every number on this sheet is a formula over the Jobs sheet. Pick a week in the orange cell.', 'muted', { span: 9 });
    put('B3', 'Week starting', 'label-right');
    put('C3', null, 'picker', { span: 2, node: weekPicker() });
    put('E3', 'to', 'center');
    put('F3', dayMonthYear(s.weekEnd), 'strong center', { formula: true });
    put('H3', 'Figures as of', 'label-right');
    put('I3', dayMonthYear(s.asOf), 'strong', { span: 2, formula: true });

    const kpis = [
      ['B', 'Jobs done', k.jobsDone, String], ['C', 'Hours on site', k.hours, (v) => hrs.format(v)],
      ['D', 'Work done (net)', k.net, eur0.format], ['E', 'Invoiced (incl. VAT)', k.invoiced, eur0.format],
      ['F', 'Paid in', k.paidIn, eur0.format], ['H', 'Unpaid', k.unpaid, eur0.format],
      ['I', 'Overdue', k.overdue, eur0.format], ['J', 'Jobs to invoice', k.toInvoice, String],
    ];
    for (const [col, label, value, fmt] of kpis) {
      const tone = label === 'Overdue' ? ' kpi--bad' : label === 'Jobs to invoice' ? ' kpi--warn' : '';
      put(`${col}5`, label.toUpperCase(), `kpi-label${tone}`);
      put(`${col}6`, fmt(value), `kpi-value${tone}`, { formula: true });
    }

    put('B8', 'By engineer', 'section');
    put('H8', 'Unpaid invoices by age', 'section');
    ['ENGINEER', 'JOBS', 'HOURS', 'NET €', 'AVERAGE JOB'].forEach((h, i) => put(`${'BCDEF'[i]}9`, h, i ? 'th num' : 'th'));
    ['DAYS OVERDUE', 'INVOICES', 'TOTAL €'].forEach((h, i) => put(`${'HIJ'[i]}9`, h, i ? 'th num' : 'th'));
    const maxNet = Math.max(1, ...s.byEngineer.map((e) => e.net));
    s.byEngineer.forEach((e, i) => {
      const r = 10 + i;
      put(`B${r}`, e.engineer, 'td');
      put(`C${r}`, String(e.jobs), 'td num', { formula: true });
      put(`D${r}`, hrs.format(e.hours), 'td num', { formula: true });
      put(`E${r}`, eur0.format(e.net), 'td num bar', { formula: true, bar: e.net / maxNet });
      put(`F${r}`, eur0.format(e.jobs ? e.net / e.jobs : 0), 'td num', { formula: true });
    });
    put('B13', 'Total', 'td total');
    put('C13', String(k.jobsDone), 'td num total', { formula: true });
    put('D13', hrs.format(k.hours), 'td num total', { formula: true });
    put('E13', eur0.format(k.net), 'td num total', { formula: true });
    put('F13', eur0.format(k.jobsDone ? k.net / k.jobsDone : 0), 'td num total', { formula: true });
    s.ageing.forEach((a, i) => {
      const r = 10 + i;
      const late = i >= 2 && a.invoices > 0 ? ' late' : '';
      put(`H${r}`, a.age, `td${late}`);
      put(`I${r}`, String(a.invoices), `td num${late}`, { formula: true });
      put(`J${r}`, eur0.format(a.total), `td num${late}`, { formula: true });
    });
    put('H14', 'Total unpaid', 'td total');
    put('I14', String(s.ageing.reduce((t, a) => t + a.invoices, 0)), 'td num total', { formula: true });
    put('J14', eur0.format(k.unpaid), 'td num total', { formula: true });

    put('B16', 'By job type', 'section');
    put('H16', 'Last 8 weeks', 'section');
    ['JOB TYPE', 'JOBS', 'NET €'].forEach((h, i) => put(`${'BCD'[i]}17`, h, i ? 'th num' : 'th'));
    ['WEEK STARTING', 'JOBS', 'NET €'].forEach((h, i) => put(`${'HIJ'[i]}17`, h, i ? 'th num' : 'th'));
    const maxType = Math.max(1, ...s.byType.map((t) => t.net));
    s.byType.forEach((t, i) => {
      const r = 18 + i;
      put(`B${r}`, t.jobType, 'td');
      put(`C${r}`, String(t.jobs), 'td num', { formula: true });
      put(`D${r}`, eur0.format(t.net), 'td num bar', { formula: true, bar: t.net / maxType });
    });
    put('B24', 'Total', 'td total');
    put('C24', String(k.jobsDone), 'td num total', { formula: true });
    put('D24', eur0.format(k.net), 'td num total', { formula: true });
    s.trend.forEach((t, i) => {
      const r = 18 + i;
      const cur = i === s.trend.length - 1 ? ' current' : '';
      put(`H${r}`, shortDay(t.week), `td num${cur}`, { formula: true });
      put(`I${r}`, String(t.jobs), `td num${cur}`, { formula: true });
      put(`J${r}`, eur0.format(t.net), `td num${cur}`, { formula: true });
    });
    put('B26', 'Work done each week (net €), last 8 weeks', 'section', { span: 9 });
    put('B27', null, 'chart', { span: 9, node: trendChart(s.trend) });

    const table = el('table', { class: 'grid grid--report' });
    const colgroup = el('colgroup', {}, el('col', { class: 'rn' }));
    const widths = { A: 2.5, B: 27, C: 15, D: 15, E: 15, F: 15, G: 3, H: 18, I: 15, J: 15 };
    COLS.forEach((c) => colgroup.append(el('col', { style: `width:${widths[c] * 7.2}px` })));
    table.append(colgroup);
    table.append(el('thead', {}, el('tr', {}, el('th', { class: 'corner' }), ...COLS.map((c) => el('th', {}, c)))));
    const body = el('tbody');
    for (let r = 1; r <= 27; r++) {
      const tr = el('tr', { class: r === 27 ? 'chart-row' : '' }, el('th', { class: 'rn' }, String(r)));
      for (let c = 0; c < COLS.length; c++) {
        const ref = COLS[c] + r;
        const cell = cells[ref];
        if (!cell) {
          tr.append(el('td'));
          continue;
        }
        const td = el('td', { class: cell.cls });
        if (cell.span) td.colSpan = cell.span;
        if (cell.node) td.append(cell.node);
        else if (cell.bar !== undefined) {
          td.append(el('span', { class: 'bar', style: `width:${Math.round(cell.bar * 100)}%` }), el('span', { class: 'bar__value' }, cell.value));
        } else td.textContent = cell.value;
        if (cell.formula) {
          td.dataset.cell = ref;
          td.tabIndex = 0;
          td.classList.add('has-formula');
        }
        tr.append(td);
        c += (cell.span || 1) - 1;
      }
      body.append(tr);
    }
    table.append(body);
    const host = document.getElementById('report-body');
    const selected = document.querySelector('#report-body .is-selected');
    host.replaceChildren(table);
    reportFormula(selected ? selected.dataset.cell : 'D6');
    document.getElementById('jobs-asof').textContent = longDay(s.asOf);
    return s;
  }

  function weekPicker() {
    const select = el('select', { id: 'week', 'aria-label': 'Week starting' });
    for (const w of DATA.weeks) {
      const opt = el('option', { value: w }, longDay(day(w)));
      if (w === state.week) opt.selected = true;
      select.append(opt);
    }
    select.addEventListener('change', () => {
      state.week = select.value;
      render();
      document.getElementById('week').focus();
    });
    return select;
  }

  function trendChart(trend) {
    const W = 760, H = 210, padL = 64, padB = 28, padT = 22;
    const max = Math.max(1, ...trend.map((t) => t.net));
    const step = Math.pow(10, Math.floor(Math.log10(max)));
    const top = Math.ceil(max / step) * step;
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', 'Bar chart of work done each week, net euro, last 8 weeks: ' +
      trend.map((t) => `${shortDay(t.week)} ${eur0.format(t.net)}`).join(', '));
    const add = (tag, attrs, text) => {
      const n = document.createElementNS(ns, tag);
      for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
      if (text !== undefined) n.textContent = text;
      svg.append(n);
    };
    const y = (v) => padT + (H - padT - padB) * (1 - v / top);
    for (let i = 0; i <= 4; i++) {
      const v = (top / 4) * i;
      add('line', { x1: padL, x2: W - 8, y1: y(v), y2: y(v), class: 'gridline' });
      add('text', { x: padL - 8, y: y(v) + 4, class: 'axis', 'text-anchor': 'end' }, eur0.format(v));
    }
    const slot = (W - padL - 8) / trend.length;
    trend.forEach((t, i) => {
      const x = padL + slot * i + slot * 0.18;
      const w = slot * 0.64;
      const cur = i === trend.length - 1;
      add('rect', { x, y: y(t.net), width: w, height: Math.max(0, y(0) - y(t.net)), rx: 2, class: cur ? 'bar-current' : 'bar-past' });
      if (t.net > 0) add('text', { x: x + w / 2, y: y(t.net) - 6, class: 'value', 'text-anchor': 'middle' }, eur0.format(t.net));
      add('text', { x: x + w / 2, y: H - 8, class: 'axis', 'text-anchor': 'middle' }, shortDay(t.week));
    });
    return svg;
  }

  // ---------------------------------------------------------------------------
  // Jobs sheet
  // ---------------------------------------------------------------------------

  function renderJobs(s) {
    const when = s.asOf;
    const week = day(state.week);
    const rows = jobs.map((j, i) => {
      const p = gs.priceJob(j, DATA.prices, DATA.settings);
      const st = gs.paymentState(j, p, when, DATA.settings);
      return { j, p, st, row: FIRST_JOB_ROW + i, week: gs.weekStart(j.date) };
    });
    const shown = rows.filter((x) => {
      if (state.filter === 'week') return x.week.getTime() === week.getTime();
      if (state.filter === 'action') return x.st.daysOverdue > 0 || x.st.flag === 'Invoice to send';
      return true;
    });
    const money = (v) => (v === null ? '' : eur2.format(v));
    const table = el('table', { class: 'grid grid--jobs' });
    table.append(el('thead', {},
      el('tr', { class: 'letters' }, el('th', { class: 'corner' }), ...JOB_COLS.map((c, i) => el('th', { class: i ? '' : 'frozen' }, c)), el('th', { class: 'spare' }, 'S')),
      el('tr', { class: 'headers' }, el('th', { class: 'rn' }, '4'),
        ...JOB_HEADERS.map((h, i) => el('th', { class: i >= 11 ? 'auto' : i === 0 ? 'frozen' : '' }, h)), el('th', { class: 'spare' }))));
    const body = el('tbody');
    for (const x of shown) {
      const { j, p, st } = x;
      const cls = j.status === 'Cancelled' ? 'cancel' : st.daysOverdue > 0 ? 'overdue' : st.flag === 'Invoice to send' ? 'toinv' : '';
      const typed = [j.jobNo, ddmmyyyy(j.date), j.customer, j.town, j.engineer, j.jobType,
        j.hours === null ? '' : hrs.format(j.hours), j.materials === null ? '' : eur2.format(j.materials), j.status,
        ddmmyyyy(j.invoiced), ddmmyyyy(j.paid)];
      const auto = [ddmmyyyy(x.week), money(p.net), money(p.vat), money(p.total), ddmmyyyy(p.due),
        st.daysOverdue === null ? '' : String(st.daysOverdue), st.flag];
      const tr = el('tr', { class: cls }, el('th', { class: 'rn' }, String(x.row)));
      // Column A stays in view while scrolling sideways, like the workbook's frozen panes.
      typed.forEach((v, i) => tr.append(el('td', { class: [6, 7].includes(i) ? 'num' : i === 0 ? 'frozen' : '' }, v)));
      auto.forEach((v, i) => {
        const col = JOB_COLS[11 + i];
        const flagCls = i === 6 ? (v === 'Paid' ? ' flag-paid' : v.startsWith('Overdue') ? ' flag-bad' : v === 'Invoice to send' ? ' flag-warn' : '') : '';
        tr.append(el('td', { class: `auto has-formula${[1, 2, 3, 5].includes(i) ? ' num' : ''}${flagCls}`, tabindex: '0', dataset: { cell: `${col}${x.row}` } }, v));
      });
      // An empty column S, as in a real sheet, so the grid can scroll until column R is fully in view.
      tr.append(el('td', { class: 'spare' }));
      body.append(tr);
    }
    if (!shown.length) body.append(el('tr', {}, el('td', { colspan: String(JOB_COLS.length + 2), class: 'empty' }, 'Nothing to chase as of this week.')));
    table.append(body);
    document.getElementById('jobs').replaceWith(Object.assign(table, { id: 'jobs' }));
    const first = shown[0];
    jobFormula(first ? `M${first.row}` : 'M5');
  }

  function jobFormula(ref) {
    const [, col, row] = /^([A-Z])(\d+)$/.exec(ref);
    const template = DATA.formulas.jobs[col] || '';
    showFormula(ref, template.split('{row}').join(row), document.querySelector(`#jobs [data-cell="${ref}"]`),
      document.getElementById('jobs-cell'), document.getElementById('jobs-formula'));
  }

  // ---------------------------------------------------------------------------
  // Tidy pasted rows
  // ---------------------------------------------------------------------------

  function parseCsv(text) {
    return text.trim().split('\n').slice(1).map((line) => {
      const cells = [];
      let cell = '';
      let quoted = false;
      for (const ch of line) {
        if (ch === '"') quoted = !quoted;
        else if (ch === ',' && !quoted) { cells.push(cell); cell = ''; } else cell += ch;
      }
      cells.push(cell);
      return cells;
    });
  }

  async function setUpTidy() {
    const res = await fetch('data/messy-rows-to-paste.csv');
    const rows = parseCsv(await res.text());
    const lists = { engineers: DATA.engineers, towns: DATA.towns, jobTypes: Object.keys(DATA.prices), statuses: DATA.statuses, year: 2026 };
    const results = rows.map((r) => gs.tidyRow(r, lists));
    const button = document.getElementById('run-tidy');
    const status = document.getElementById('tidy-status');
    const problemsEl = document.getElementById('tidy-problems');
    let tidied = false;

    const draw = () => {
      const table = el('table', { class: 'grid grid--tidy', id: 'tidy' });
      table.append(el('thead', {}, el('tr', { class: 'headers' }, el('th', { class: 'rn' }, ''),
        ...JOB_HEADERS.slice(0, 11).map((h) => el('th', {}, h)))));
      const body = el('tbody');
      rows.forEach((row, i) => {
        const res = results[i];
        const tr = el('tr', {}, el('th', { class: 'rn' }, String(FIRST_JOB_ROW + jobs.length + i)));
        row.forEach((raw, c) => {
          let text = raw;
          let cls = '';
          let title = '';
          if (tidied) {
            const v = res.values[c];
            text = v instanceof Date ? ddmmyyyy(v) : typeof v === 'number' ? String(v) : v;
            const problem = res.problems.find((p) => p.field === c);
            const change = res.changes.find((x) => x.field === c);
            if (problem) { cls = 'problem'; title = problem.message; } else if (change) { cls = 'changed'; title = `Was: "${raw}"`; }
          }
          const td = el('td', { class: cls }, text);
          if (title) td.title = title;
          tr.append(td);
        });
        body.append(tr);
      });
      table.append(body);
      document.getElementById('tidy').replaceWith(table);
    };

    button.addEventListener('click', () => {
      tidied = !tidied;
      draw();
      const fixes = results.reduce((t, r) => t + r.changes.length, 0);
      const flagged = results.filter((r) => r.problems.length);
      button.textContent = tidied ? 'Show the rows as pasted' : 'Run Tidy pasted rows';
      status.textContent = tidied ? `${fixes} fixes made. ${flagged.length} rows need a look.` : '';
      problemsEl.replaceChildren(...(tidied ? [
        el('span', { class: 'key key--changed' }), ' fixed (hover for the original)  ',
        el('span', { class: 'key key--problem' }), ' needs a person: ',
        flagged.map((r) => `${r.values[0]}: ${r.problems.map((p) => p.message).join(' ')}`).join(' · '),
      ] : []));
    });
    draw();
  }

  // ---------------------------------------------------------------------------

  function render() {
    const s = renderReport();
    renderJobs(s);
  }

  function wireFormulaBars() {
    document.getElementById('report').addEventListener('click', (e) => {
      const td = e.target.closest('[data-cell]');
      if (td) reportFormula(td.dataset.cell);
    });
    document.getElementById('jobs').parentElement.addEventListener('click', (e) => {
      const td = e.target.closest('[data-cell]');
      if (td) jobFormula(td.dataset.cell);
    });
    for (const id of ['report', 'jobs']) {
      document.getElementById(id === 'report' ? 'report' : 'jobs').closest('.sheet').addEventListener('keydown', (e) => {
        const td = e.target.closest && e.target.closest('[data-cell]');
        if (td && (e.key === 'Enter' || e.key === ' ')) {
          e.preventDefault();
          (id === 'report' ? reportFormula : jobFormula)(td.dataset.cell);
        }
      });
    }
    document.querySelectorAll('.chip').forEach((chip) => chip.addEventListener('click', () => {
      state.filter = chip.dataset.filter;
      document.querySelectorAll('.chip').forEach((c) => c.classList.toggle('is-on', c === chip));
      render();
    }));
  }

  loadAppsScript()
    .then((loaded) => {
      gs = loaded;
      wireFormulaBars();
      render();
      return setUpTidy();
    })
    .catch((err) => {
      document.getElementById('report-body').replaceChildren(el('p', { class: 'error' },
        'The preview runs the sample\'s Apps Script files, so it needs to be opened through a web server ' +
        '(for example python3 -m http.server from the repository root). ' + err.message));
    });

  // Exposed for the gallery composition, which captures the report at a set week.
  window.trackerPreview = { setWeek: (w) => { state.week = w; render(); }, isoOf };
})();
