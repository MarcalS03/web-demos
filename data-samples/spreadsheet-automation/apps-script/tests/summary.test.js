// summariseWeek() must give the same figures as the Python build, which the Python tests in turn
// check against the workbook's Excel formulas. Run with: node --test apps-script/tests/
'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { loadGs, day, iso, readFixture } = require('./load-gs');

const gs = loadGs();
const fixture = readFixture();
const today = day(fixture.today);

/** Dates to ISO strings, so results compare with the JSON fixture. */
function plain(value) {
  if (value instanceof Date) return iso(value);
  if (Array.isArray(value)) return value.map(plain);
  if (value && typeof value === 'object') return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, plain(v)]));
  return value;
}

/** Deep comparison with money compared to the cent. */
function assertClose(actual, expected, where = 'summary') {
  if (typeof expected === 'number') {
    assert.equal(typeof actual, 'number', `${where}: expected a number, got ${actual}`);
    assert.ok(Math.abs(actual - expected) < 0.005, `${where}: ${actual} != ${expected}`);
  } else if (Array.isArray(expected)) {
    assert.equal(actual.length, expected.length, `${where}: length`);
    expected.forEach((e, i) => assertClose(actual[i], e, `${where}[${i}]`));
  } else if (expected && typeof expected === 'object') {
    assert.deepEqual(Object.keys(actual).sort(), Object.keys(expected).sort(), `${where}: keys`);
    for (const k of Object.keys(expected)) assertClose(actual[k], expected[k], `${where}.${k}`);
  } else {
    assert.equal(actual, expected, where);
  }
}

const summarise = (week) =>
  gs.summariseWeek(fixture.jobs, day(week), today, fixture.prices, fixture.settings, fixture.engineers);

test('the fixture covers every week of the season', () => {
  const weeks = Object.keys(fixture.weeks);
  assert.equal(weeks[0], '2026-09-07');
  assert.equal(weeks.at(-1), '2026-12-07');
  assert.equal(weeks.length, 14);
});

for (const [week, expected] of Object.entries(fixture.weeks)) {
  test(`week of ${week} matches the Python build to the cent`, () => {
    assertClose(plain(summarise(week)), expected, week);
  });
}

test('the default report week has the story the README tells', () => {
  const s = summarise('2026-11-30');
  assert.equal(s.kpis.jobsDone, 22);
  assert.equal(s.kpis.toInvoice, 2);
  assert.ok(s.kpis.overdue > 0);
  assert.ok(s.chase.some((c) => c.flag === 'Invoice to send'));
  assert.ok(s.chase.some((c) => c.flag.startsWith('Overdue')));
});

test('figures are as of today when the week is not over yet', () => {
  const s = gs.summariseWeek(fixture.jobs, day('2026-12-07'), day('2026-12-08'), fixture.prices, fixture.settings, fixture.engineers);
  assert.equal(iso(s.asOf), '2026-12-08');
  assert.equal(iso(s.weekEnd), '2026-12-13');
  assert.equal(s.kpis.jobsDone, 0, 'the week ahead is only bookings');
});

test('weekStart is the Monday, also across the clock change on 25 October', () => {
  assert.equal(iso(gs.weekStart(day('2026-10-25'))), '2026-10-19'); // Sunday, clocks go back
  assert.equal(iso(gs.weekStart(day('2026-10-26'))), '2026-10-26');
  assert.equal(iso(gs.weekStart(day('2026-12-06'))), '2026-11-30');
  assert.equal(gs.daysBetween(day('2026-10-24'), day('2026-10-26')), 2);
});

test('priceJob matches the prices on the trades site, VAT included', () => {
  const price = (jobType, hours, materials = 0) =>
    gs.priceJob({ status: 'Done', jobType, hours, materials, invoiced: null }, fixture.prices, fixture.settings).total;
  assert.equal(price('Emergency call-out', 0.5), 95);
  assert.equal(price('Boiler service', 1.5), 120);
  assert.equal(price('Leak & burst pipe repair', 1), 85);
  assert.equal(price('Radiators & heating controls', 2), 180);
  // Extra hours and materials: 74.89 + 0.5 x 55 + 38.40 = 140.79 net, + 19.01 VAT.
  assert.equal(price('Leak & burst pipe repair', 1.5, 38.4), 159.8);
});

test('booked and cancelled jobs are not charged', () => {
  for (const status of ['Booked', 'Cancelled']) {
    const p = gs.priceJob({ status, jobType: 'Boiler service', hours: 1 }, fixture.prices, fixture.settings);
    assert.equal(p.total, null);
  }
});

test('an unknown job type is an error, not a silent zero', () => {
  assert.throws(() => gs.priceJob({ jobNo: 'TW-1', status: 'Done', jobType: 'Gas leak' }, fixture.prices, fixture.settings), /not on the price list/);
});

test('paymentState covers every flag', () => {
  const settings = fixture.settings;
  const job = (o) => ({ status: 'Done', date: day('2026-11-02'), invoiced: day('2026-11-03'), paid: null, ...o });
  const state = (o, when) => {
    const j = job(o);
    return gs.paymentState(j, gs.priceJob({ ...j, jobType: 'Boiler service', hours: 1 }, fixture.prices, settings), day(when), settings);
  };
  assert.deepEqual(state({}, '2026-11-10'), { daysOverdue: 0, flag: 'Not due yet' });
  assert.deepEqual(state({}, '2026-11-18'), { daysOverdue: 1, flag: 'Overdue 1 day' });
  assert.deepEqual(state({}, '2026-12-06'), { daysOverdue: 19, flag: 'Overdue 19 days' });
  assert.deepEqual(state({ paid: day('2026-11-20') }, '2026-12-06'), { daysOverdue: null, flag: 'Paid' });
  assert.deepEqual(state({ paid: day('2026-11-20') }, '2026-11-19'), { daysOverdue: 2, flag: 'Overdue 2 days' });
  assert.deepEqual(state({ invoiced: null }, '2026-11-04'), { daysOverdue: null, flag: '' });
  assert.deepEqual(state({ invoiced: null }, '2026-11-05'), { daysOverdue: null, flag: 'Invoice to send' });
  assert.deepEqual(state({ status: 'Cancelled' }, '2026-12-06'), { daysOverdue: null, flag: '' });
  assert.deepEqual(state({}, '2026-11-01'), { daysOverdue: null, flag: '' });
});

test('round2 rounds half away from zero like Excel', () => {
  assert.equal(gs.round2(10.115), 10.12);
  assert.equal(gs.round2(14.27355), 14.27);
  assert.equal(gs.round2(-1.005), -1.01);
});
