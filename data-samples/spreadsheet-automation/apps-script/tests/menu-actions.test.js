// The menu actions run end to end against an in-memory fake spreadsheet (fake-sheets.js): what
// they write to the sheet, what they email and what they schedule. The Google side itself
// (real menus, PDF export, sending mail) can only be checked in Google Sheets; see the README.
'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { loadGs, day, iso, readFixture } = require('./load-gs');
const { FakeSpreadsheet, fakeServices } = require('./fake-sheets');

const fixture = readFixture();
const MESSY_ROW = ['TW 612', '7/12/26', "mary o'neill", 'dundalk, co. louth', 'dec', 'BS', '1', '', 'done', '7/12/26', '7/12/26'];

/** A spreadsheet laid out like the imported workbook, with the sample jobs on the Jobs sheet. */
function trackerSpreadsheet({ reportWeek = '2026-11-30' } = {}) {
  const ss = new FakeSpreadsheet();
  ss.addSheet('Start here');
  ss.addSheet('Weekly report');
  const jobs = ss.addSheet('Jobs');
  ss.addSheet('Price list');
  const rows = fixture.jobs.map((j) => [j.jobNo, j.date, j.customer, j.town, j.engineer, j.jobType, j.hours ?? '',
    j.materials ?? '', j.status, j.invoiced ?? '', j.paid ?? '']);
  jobs.getRange(5, 1, rows.length, 11).setValues(rows);
  // The formula columns fill every row to 1,004 and show "", so Sheets counts those rows as used.
  for (let r = 5; r <= 1004; r++) jobs.set('values', r, 12, '');
  const types = Object.keys(fixture.prices);
  ss.name('ReportWeek', [day(reportWeek)]);
  ss.name('VATRate', [fixture.settings.vatRate]);
  ss.name('PaymentTerms', [fixture.settings.paymentTerms]);
  ss.name('InvoiceWithin', [fixture.settings.invoiceWithin]);
  ss.name('PriceJobType', types);
  ss.name('PriceFixed', types.map((t) => fixture.prices[t].fixed));
  ss.name('PriceIncluded', types.map((t) => fixture.prices[t].included));
  ss.name('PriceHourly', types.map((t) => fixture.prices[t].hourly));
  ss.name('ListEngineers', fixture.engineers);
  ss.name('ListTowns', ['Dundalk', 'Blackrock', 'Carlingford', 'Castlebellingham', 'Ardee', 'Dunleer', 'Drogheda']);
  ss.name('ListStatus', ['Booked', 'Done', 'Cancelled']);
  return ss;
}

/** Run with "today" pinned to the story's Monday 7 December 2026. */
function atStoryToday(fn) {
  const RealDate = Date;
  const now = new RealDate(2026, 11, 7, 9, 0).getTime();
  global.Date = class extends RealDate {
    constructor(...args) { super(...(args.length ? args : [now])); }
    static now() { return now; }
    // Dates made before the clock was pinned (the sheet's cells) are still Dates.
    static [Symbol.hasInstance](x) { return x instanceof RealDate; }
  };
  try { return fn(); } finally { global.Date = RealDate; }
}

test('onOpen adds the Tidewell tools menu, and every item has a function behind it', () => {
  const ss = trackerSpreadsheet();
  const fake = fakeServices(ss);
  const gs = loadGs(fake.services);
  gs.onOpen();
  assert.equal(fake.menus.length, 1);
  assert.equal(fake.menus[0].title, 'Tidewell tools');
  const handlers = fake.menus[0].items.filter((i) => i.length === 2).map((i) => i[1]);
  assert.equal(handlers.length, 6);
  for (const fn of handlers) assert.equal(typeof gs[fn], 'function', fn);
});

test('Tidy pasted rows fixes a pasted row, flags what it cannot fix and leaves clean rows alone', () => {
  const ss = trackerSpreadsheet();
  const jobs = ss.getSheetByName('Jobs');
  const first = 5 + fixture.jobs.length;
  jobs.getRange(first, 1, 1, 11).setValues([MESSY_ROW]);
  jobs.getRange(first + 1, 1, 1, 11).setValues([['TW-0613', '31/11/2026', 'Kevin Toal', 'Blackrock', 'Pat', 'Boiler service', 1, '', 'Done', '', '']]);
  const before = jobs.getRange(5, 1, fixture.jobs.length, 11).getValues();
  const fake = fakeServices(ss);
  atStoryToday(() => loadGs(fake.services).tidyPastedRows());

  const tidied = jobs.getRange(first, 1, 1, 11).getValues()[0].map((v) => (v instanceof Date ? iso(v) : v));
  assert.deepEqual(tidied, ['TW-0612', '2026-12-07', "Mary O'Neill", 'Dundalk', 'Declan Hanratty', 'Boiler service', 1, '', 'Done', '2026-12-07', '2026-12-07']);
  assert.deepEqual(jobs.getRange(5, 1, fixture.jobs.length, 11).getValues(), before, 'clean rows unchanged');

  const bad = jobs.getRange(first + 1, 1, 1, 11);
  assert.equal(bad.getBackgrounds()[0][1], '#fdecea', 'impossible date highlighted');
  assert.equal(bad.getBackgrounds()[0][4], '#fdecea', 'unknown engineer highlighted');
  assert.equal(bad.getBackgrounds()[0][0], '#ffffff');
  assert.match(bad.getNotes()[0][4], /"Pat" is not in the engineer list/);
  assert.equal(ss.toasts.at(-1), '9 fixes made. 1 row(s) need a look: see the red cells and their notes.');
});

test('Tidy pasted rows clears an old highlight once the cell is fixed', () => {
  const ss = trackerSpreadsheet();
  const jobs = ss.getSheetByName('Jobs');
  const row = 5 + fixture.jobs.length;
  jobs.getRange(row, 1, 1, 11).setValues([['TW-0613', '1/12/26', 'Kevin Toal', 'Blackrock', 'Pat', 'Boiler service', 1, '', 'Done', '', '']]);
  const fake = fakeServices(ss);
  const gs = loadGs(fake.services);
  gs.tidyPastedRows();
  assert.equal(jobs.getRange(row, 5).getBackgrounds()[0][0], '#fdecea');
  jobs.getRange(row, 5).setValue('Declan');
  gs.tidyPastedRows();
  assert.equal(jobs.getRange(row, 5).getValue(), 'Declan Hanratty');
  assert.equal(jobs.getRange(row, 5).getBackgrounds()[0][0], '#ffffff');
  assert.equal(jobs.getRange(row, 5).getNotes()[0][0], '');
});

test('Build weekly summary tab writes the picked week as values', () => {
  const ss = trackerSpreadsheet();
  const fake = fakeServices(ss);
  atStoryToday(() => loadGs(fake.services).buildWeeklySummaryFromMenu());
  const tab = ss.getSheetByName('Week of 30 Nov 2026');
  assert.ok(tab, 'tab created');
  assert.equal(ss.getSheets().at(-1), tab, 'added as the last tab');
  assert.equal(ss.active, tab);
  const expected = fixture.weeks['2026-11-30'].kpis;
  const headline = Object.fromEntries(tab.getRange(4, 1, 8, 2).getValues());
  assert.equal(headline['Jobs done'], expected.jobsDone);
  assert.equal(headline['Hours on site'], expected.hours);
  assert.ok(Math.abs(headline['Work done (net)'] - expected.net) < 0.005);
  assert.ok(Math.abs(headline.Overdue - expected.overdue) < 0.005);
  assert.equal(headline['Jobs to invoice'], expected.toInvoice);
  assert.match(tab.getRange('A2').getValue(), /^Figures as of 6 Dec 2026\./);

  atStoryToday(() => loadGs(fake.services).buildWeeklySummaryFromMenu());
  assert.equal(ss.getSheets().filter((s) => s.name === 'Week of 30 Nov 2026').length, 1, 'rebuilding replaces the tab');
});

test('Email weekly report sends one PDF of the summary tab, then shows every tab again', () => {
  const ss = trackerSpreadsheet();
  ss.getSheetByName('Price list').hidden = true; // a tab the owner hid stays hidden
  const fake = fakeServices(ss, { email: 'owner@example.com' });
  atStoryToday(() => loadGs(fake.services).emailWeeklyReportFromMenu());

  assert.equal(fake.sent.length, 1);
  const mail = fake.sent[0];
  assert.equal(mail.to, 'owner@example.com');
  assert.equal(mail.subject, 'Tidewell weekly report: week of 30 Nov 2026');
  assert.equal(mail.attachments.length, 1);
  assert.equal(mail.attachments[0].mime, 'application/pdf');
  assert.equal(mail.attachments[0].name, 'Tidewell weekly report: week of 30 Nov 2026.pdf');
  assert.deepEqual(mail.attachments[0].visible, ['Week of 30 Nov 2026'], 'only the summary tab is in the PDF');
  assert.deepEqual(ss.getSheets().filter((s) => s.hidden).map((s) => s.name), ['Price list']);
  assert.match(mail.htmlBody, /Invoice to send/);
  assert.equal(ss.toasts.at(-1), 'Weekly report sent to owner@example.com.');
});

test('the report goes to the address set from the menu', () => {
  const ss = trackerSpreadsheet();
  const fake = fakeServices(ss, { prompt: 'accounts@example.com' });
  const gs = loadGs(fake.services);
  gs.setReportEmail();
  atStoryToday(() => gs.emailWeeklyReportFromMenu());
  assert.equal(fake.sent[0].to, 'accounts@example.com');
});

test('a mistyped report address is refused', () => {
  const ss = trackerSpreadsheet();
  const fake = fakeServices(ss, { prompt: 'accounts at example' });
  loadGs(fake.services).setReportEmail();
  assert.deepEqual(fake.properties, {});
  assert.match(fake.ui.alerts[0], /does not look like an email address/);
});

test('the Monday email: one trigger, Monday 8:00, last week; and it can be stopped', () => {
  const ss = trackerSpreadsheet();
  const fake = fakeServices(ss);
  const gs = loadGs(fake.services);
  gs.installMondayEmail();
  gs.installMondayEmail();
  assert.equal(fake.triggers.length, 1, 'installing twice does not send twice');
  assert.deepEqual({ fn: fake.triggers[0].fn, day: fake.triggers[0].day, hour: fake.triggers[0].hour },
    { fn: 'sendLastWeeksReport', day: 'MONDAY', hour: 8 });

  atStoryToday(() => gs.sendLastWeeksReport());
  assert.equal(fake.sent[0].subject, 'Tidewell weekly report: week of 30 Nov 2026');

  gs.removeMondayEmail();
  assert.equal(fake.triggers.length, 0);
  assert.equal(ss.toasts.at(-1), 'The Monday email is off.');
});

test('the email body escapes customer names and formats euro', () => {
  const gs = loadGs();
  const s = gs.summariseWeek(fixture.jobs, day('2026-11-30'), day('2026-12-07'), fixture.prices, fixture.settings, fixture.engineers);
  s.chase = [{ jobNo: 'TW-1', customer: 'Smyth & Sons <Ltd>', total: 1234.5, flag: 'Overdue 3 days' }];
  const html = gs.reportEmailHtml(s);
  assert.match(html, /Smyth &amp; Sons &lt;Ltd&gt;, €1,234\.50: Overdue 3 days/);
  assert.equal(gs.euro(-12.5), '-€12.50');
  assert.equal(gs.euro(1234567), '€1,234,567.00');
});

test('hours on site are rounded for the email, not shown with float noise', () => {
  const gs = loadGs();
  const jobs = [1.1, 2.2].map((hours, i) => ({
    jobNo: 'TW-' + i, date: day('2026-12-01'), customer: 'A', town: 'Dundalk', engineer: fixture.engineers[0],
    jobType: 'Boiler service', hours, materials: 0, status: 'Done', invoiced: null, paid: null,
  }));
  const s = gs.summariseWeek(jobs, day('2026-11-30'), day('2026-12-07'), fixture.prices, fixture.settings, fixture.engineers);
  assert.equal(s.kpis.hours, 3.3);
  assert.equal(s.byEngineer[0].hours, 3.3);
  assert.match(gs.reportEmailHtml(s), /Hours on site<\/td><td[^>]*><b>3\.3<\/b>/);
});

test('every file is listed in the setup guide', () => {
  const readme = fs.readFileSync(path.join(__dirname, '..', '..', 'README.md'), 'utf8');
  for (const f of ['Config.gs', 'Tidy.gs', 'Summary.gs', 'Report.gs', 'Menu.gs', 'appsscript.json']) {
    assert.ok(readme.includes(f), `README mentions ${f}`);
  }
});
