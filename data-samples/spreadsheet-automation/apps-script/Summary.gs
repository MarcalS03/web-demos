/**
 * Tidewell tools > Build weekly summary tab.
 *
 * The Weekly report sheet is live formulas, so it changes whenever a job changes. This writes a
 * frozen copy of one week as plain values on its own tab ("Week of 30 Nov 2026"): the record that
 * gets emailed, and that still says the same thing next month.
 *
 * summariseWeek() works the numbers out with the same rules as the workbook's formulas. It is a
 * plain function, so tests/summary.test.js checks it against the Python build's figures, which in
 * turn are checked against the Excel formulas. All three must agree to the cent.
 */

const DAY_MS_ = 24 * 60 * 60 * 1000;
const AGE_BUCKETS_ = [['Not due yet', 0, 0], ['1 to 30 days', 1, 30], ['31 to 60 days', 31, 60], ['Over 60 days', 61, Infinity]];
const TREND_WEEKS_ = 8;

/** Menu action: summarise the week picked on the Weekly report sheet. */
function buildWeeklySummaryFromMenu() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sheet = writeSummaryTab_(ss, weekSummary_(ss, ss.getRangeByName(TIDEWELL.names.reportWeek).getValue()));
  ss.setActiveSheet(sheet);
  ss.toast('Wrote the "' + sheet.getName() + '" tab.', 'Tidewell tools');
}

/** The summary of the week a date falls in, as of today, from what the workbook holds now. */
function weekSummary_(ss, week) {
  const data = readTracker_(ss);
  return summariseWeek(data.jobs, weekStart(week), startOfDay(new Date()), data.prices, data.settings, data.engineers);
}

/** Write (or rewrite) the "Week of ..." tab for a summary, as the last tab. */
function writeSummaryTab_(ss, s) {
  const name = 'Week of ' + formatDay(s.week);
  const old = ss.getSheetByName(name);
  if (old) ss.deleteSheet(old);
  const sheet = ss.insertSheet(name, ss.getSheets().length);
  writeSummary_(sheet, s);
  return sheet;
}

/** Jobs, prices and rules, read from the workbook. */
function readTracker_(ss) {
  const n = TIDEWELL.names;
  const value = function (name) { return ss.getRangeByName(name).getValue(); };
  const column = function (name) { return ss.getRangeByName(name).getValues().map(function (r) { return r[0]; }); };
  const types = column(n.priceJobType);
  const fixed = column(n.priceFixed);
  const included = column(n.priceIncluded);
  const hourly = column(n.priceHourly);
  const prices = {};
  types.forEach(function (t, i) {
    if (t) prices[t] = { fixed: fixed[i], included: included[i], hourly: hourly[i] };
  });

  const sheet = ss.getSheetByName(TIDEWELL.sheets.jobs);
  const first = TIDEWELL.jobs.firstRow;
  const rows = sheet.getLastRow() < first ? [] :
    sheet.getRange(first, 1, sheet.getLastRow() - first + 1, TIDEWELL.jobs.inputColumns).getValues();
  return {
    jobs: rows.filter(function (r) { return !isBlankRow(r); }).map(rowToJob),
    prices: prices,
    settings: { vatRate: value(n.vatRate), paymentTerms: value(n.paymentTerms), invoiceWithin: value(n.invoiceWithin) },
    engineers: column(n.engineers).filter(String),
  };
}

// ---------------------------------------------------------------------------
// Pure calculations, tested in Node
// ---------------------------------------------------------------------------

/** A Jobs sheet row as an object. Blank cells become null. */
function rowToJob(row) {
  const f = TIDEWELL.field;
  const date = function (v) { return v instanceof Date ? startOfDay(v) : null; };
  const num = function (v) { return typeof v === 'number' ? v : null; };
  return {
    jobNo: row[f.jobNo], date: date(row[f.date]), customer: row[f.customer], town: row[f.town],
    engineer: row[f.engineer], jobType: row[f.jobType], hours: num(row[f.hours]), materials: num(row[f.materials]),
    status: row[f.status], invoiced: date(row[f.invoiced]), paid: date(row[f.paid]),
  };
}

function startOfDay(d) {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate());
}

function addDays(d, n) {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
}

/** Whole days from a to b, safe across the clock change. */
function daysBetween(a, b) {
  return Math.round((startOfDay(b) - startOfDay(a)) / DAY_MS_);
}

/** The Monday of the week a date falls in. */
function weekStart(d) {
  return addDays(startOfDay(d), -((d.getDay() + 6) % 7));
}

/** Round half away from zero to the cent, like Excel's ROUND(x, 2). */
function round2(x) {
  return Math.sign(x) * Math.floor(Math.abs(x) * 100 + 0.5 + 1e-9) / 100;
}

function formatDay(d) {
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  return d.getDate() + ' ' + months[d.getMonth()] + ' ' + d.getFullYear();
}

/** Net, VAT and total for a finished job; null for booked or cancelled work. */
function priceJob(job, prices, settings) {
  if (job.status !== 'Done') return { net: null, vat: null, total: null, due: null };
  const p = prices[job.jobType];
  if (!p) throw new Error('Job ' + job.jobNo + ' has a job type that is not on the price list: ' + job.jobType);
  const net = round2(p.fixed + Math.max(0, (job.hours || 0) - p.included) * p.hourly + (job.materials || 0));
  const vat = round2(net * settings.vatRate);
  return { net: net, vat: vat, total: round2(net + vat), due: job.invoiced ? addDays(job.invoiced, settings.paymentTerms) : null };
}

/**
 * Payment state of a job on a given day: {daysOverdue, flag}. daysOverdue is a number only for
 * an invoice that is out and unpaid on that day (0 when not due yet), as in the Jobs sheet.
 */
function paymentState(job, priced, when, settings) {
  if (job.status !== 'Done' || job.date > when) return { daysOverdue: null, flag: '' };
  if (!job.invoiced || job.invoiced > when) {
    return { daysOverdue: null, flag: daysBetween(job.date, when) > settings.invoiceWithin ? 'Invoice to send' : '' };
  }
  if (job.paid && job.paid <= when) return { daysOverdue: null, flag: 'Paid' };
  const days = Math.max(0, daysBetween(priced.due, when));
  return { daysOverdue: days, flag: days === 0 ? 'Not due yet' : 'Overdue ' + days + (days === 1 ? ' day' : ' days') };
}

/**
 * Every number on the Weekly report sheet for one week.
 * @param {Object[]} jobs rows from rowToJob()
 * @param {Date} week the Monday the week starts on
 * @param {Date} today figures are as of the end of the week, or today if that is earlier
 * @param {Object} prices job type -> {fixed, included, hourly}
 * @param {{vatRate: number, paymentTerms: number, invoiceWithin: number}} settings
 * @param {string[]} engineers in the order to list them
 */
function summariseWeek(jobs, week, today, prices, settings, engineers) {
  const weekEnd = addDays(week, 6);
  const when = weekEnd < today ? weekEnd : today;
  const priced = jobs.map(function (job) {
    const p = priceJob(job, prices, settings);
    const state = paymentState(job, p, when, settings);
    return { job: job, week: weekStart(job.date), net: p.net, total: p.total, daysOverdue: state.daysOverdue, flag: state.flag };
  });
  const sameDay = function (a, b) { return a.getTime() === b.getTime(); };
  const done = priced.filter(function (p) { return sameDay(p.week, week) && p.job.status === 'Done'; });
  const unpaid = priced.filter(function (p) { return p.daysOverdue !== null; });
  const sum = function (list, key) { return round2(list.reduce(function (t, p) { return t + p[key]; }, 0)); };
  const hours = function (list) { return round2(list.reduce(function (t, p) { return t + (p.job.hours || 0); }, 0)); };
  const inWeek = function (d) { return d && d >= week && d <= weekEnd; };

  const byEngineer = engineers.map(function (name) {
    const mine = done.filter(function (p) { return p.job.engineer === name; });
    const net = sum(mine, 'net');
    return { engineer: name, jobs: mine.length, hours: hours(mine), net: net, average: mine.length ? round2(net / mine.length) : 0 };
  });
  const byType = Object.keys(prices).map(function (jobType) {
    const mine = done.filter(function (p) { return p.job.jobType === jobType; });
    return { jobType: jobType, jobs: mine.length, net: sum(mine, 'net') };
  });
  const ageing = AGE_BUCKETS_.map(function (b) {
    const mine = unpaid.filter(function (p) { return p.daysOverdue >= b[1] && p.daysOverdue <= b[2]; });
    return { age: b[0], invoices: mine.length, total: sum(mine, 'total') };
  });
  const trend = [];
  for (let k = TREND_WEEKS_ - 1; k >= 0; k--) {
    const wk = addDays(week, -7 * k);
    const mine = priced.filter(function (p) { return sameDay(p.week, wk) && p.job.status === 'Done'; });
    trend.push({ week: wk, jobs: mine.length, net: sum(mine, 'net') });
  }

  return {
    week: week,
    weekEnd: weekEnd,
    asOf: when,
    kpis: {
      jobsDone: done.length,
      hours: hours(done),
      net: sum(done, 'net'),
      invoiced: sum(priced.filter(function (p) { return inWeek(p.job.invoiced); }), 'total'),
      paidIn: sum(priced.filter(function (p) { return inWeek(p.job.paid); }), 'total'),
      unpaid: sum(unpaid, 'total'),
      overdue: sum(unpaid.filter(function (p) { return p.daysOverdue > 0; }), 'total'),
      toInvoice: priced.filter(function (p) { return p.flag === 'Invoice to send'; }).length,
    },
    byEngineer: byEngineer,
    byType: byType,
    ageing: ageing,
    trend: trend,
    // The individual invoices behind "Overdue" and "Invoice to send", for the office to chase.
    chase: priced
      .filter(function (p) { return p.daysOverdue > 0 || p.flag === 'Invoice to send'; })
      .sort(function (a, b) { return (b.daysOverdue || 0) - (a.daysOverdue || 0); })
      .map(function (p) {
        return { jobNo: p.job.jobNo, customer: p.job.customer, total: p.total, flag: p.flag };
      }),
  };
}

// ---------------------------------------------------------------------------
// Writing the tab
// ---------------------------------------------------------------------------

/** Lay the summary out as values: title, headline numbers, then the tables side by side. */
function writeSummary_(sheet, s) {
  const k = s.kpis;
  const euro = '"€"#,##0.00';
  sheet.getRange('A1').setValue('Tidewell Plumbing & Heating · week of ' + formatDay(s.week))
    .setFontSize(16).setFontWeight('bold').setFontColor(TIDEWELL.colours.navy);
  sheet.getRange('A2').setValue('Figures as of ' + formatDay(s.asOf) + '. Written by Tidewell tools from the Jobs sheet.')
    .setFontColor('#5a6b85');

  const headline = [
    ['Jobs done', k.jobsDone], ['Hours on site', k.hours], ['Work done (net)', k.net],
    ['Invoiced (incl. VAT)', k.invoiced], ['Paid in', k.paidIn], ['Unpaid', k.unpaid],
    ['Overdue', k.overdue], ['Jobs to invoice', k.toInvoice],
  ];
  sheet.getRange(4, 1, headline.length, 2).setValues(headline);
  sheet.getRange(6, 2, 5, 1).setNumberFormat(euro);

  const tables = [
    ['By engineer', ['Engineer', 'Jobs', 'Hours', 'Net €'],
      s.byEngineer.map(function (e) { return [e.engineer, e.jobs, e.hours, e.net]; })],
    ['By job type', ['Job type', 'Jobs', 'Net €'],
      s.byType.map(function (t) { return [t.jobType, t.jobs, t.net]; })],
    ['Unpaid invoices by age', ['Days overdue', 'Invoices', 'Total €'],
      s.ageing.map(function (a) { return [a.age, a.invoices, a.total]; })],
    ['To chase', ['Job', 'Customer', 'Total €', 'Why'],
      s.chase.map(function (c) { return [c.jobNo, c.customer, c.total === null ? '' : c.total, c.flag]; })],
  ];
  let row = 4 + headline.length + 2;
  tables.forEach(function (t) {
    sheet.getRange(row, 1).setValue(t[0]).setFontWeight('bold').setFontColor(TIDEWELL.colours.navy);
    sheet.getRange(row + 1, 1, 1, t[1].length).setValues([t[1]])
      .setFontWeight('bold').setBackground(TIDEWELL.colours.mist);
    if (t[2].length) {
      sheet.getRange(row + 2, 1, t[2].length, t[1].length).setValues(t[2]);
      const money = t[1].indexOf('Total €') !== -1 ? t[1].indexOf('Total €') : t[1].indexOf('Net €');
      sheet.getRange(row + 2, money + 1, t[2].length, 1).setNumberFormat(euro);
    } else {
      sheet.getRange(row + 2, 1).setValue('Nothing to chase.').setFontStyle('italic');
    }
    row += Math.max(t[2].length, 1) + 3;
  });
  sheet.setColumnWidth(1, 220);
  sheet.setColumnWidths(2, 3, 120);
  sheet.setColumnWidth(4, 140);
}
