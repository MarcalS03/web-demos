// The Tidy pasted rows rules, on the messy rows in data/messy-rows-to-paste.csv and on edge cases.
'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { loadGs, iso, readFixture } = require('./load-gs');

const gs = loadGs();
const fixture = readFixture();
const LISTS = {
  engineers: fixture.engineers,
  towns: ['Dundalk', 'Blackrock', 'Carlingford', 'Castlebellingham', 'Ardee', 'Dunleer', 'Drogheda'],
  jobTypes: Object.keys(fixture.prices),
  statuses: ['Booked', 'Done', 'Cancelled'],
  year: 2026,
};

/** A small CSV reader: commas, double-quoted fields, no line breaks inside fields. */
function readCsv(file) {
  const lines = fs.readFileSync(file, 'utf8').trim().split('\n');
  return lines.slice(1).map((line) => {
    const cells = [];
    let cell = '';
    let quoted = false;
    for (const ch of line) {
      if (ch === '"') quoted = !quoted;
      else if (ch === ',' && !quoted) {
        cells.push(cell);
        cell = '';
      } else cell += ch;
    }
    cells.push(cell);
    return cells;
  });
}

const MESSY = readCsv(path.join(__dirname, '..', '..', 'data', 'messy-rows-to-paste.csv'));
const shown = (row) => row.map((v) => (v instanceof Date ? iso(v) : v));

test('the messy sample rows come out tidy', () => {
  const expected = [
    ['TW-0612', '2026-12-07', "Mary O'Neill", 'Dundalk', 'Declan Hanratty', 'Boiler service', 1, '', 'Done', '2026-12-07', '2026-12-07'],
    ['TW-0613', '2026-12-08', 'Harbour Lettings Ltd', 'Dundalk', 'Aoife McCann', 'Leak & burst pipe repair', 1.5, 38.4, 'Done', '2026-12-09', ''],
    ['TW-0614', '2026-12-08', 'The Quay Guesthouse', 'Carlingford', 'Ciarán Toner', 'Radiators & heating controls', 2.5, 112.5, 'Done', '2026-12-08', ''],
    ['TW-0615', '2026-12-09', 'Seán McArdle', 'Ardee', 'Ciarán Toner', 'Emergency call-out', 0.75, 0, 'Done', '', ''],
    ['TW-0616', '2026-12-10', 'Fiona Carroll', 'Drogheda', 'Pat', 'New boiler installation', '', '', 'Booked', '', ''],
    ['TW-0617', '31/11/2026', 'Kevin Toal', 'Blackrock', 'Declan Hanratty', 'Boiler service', 1, '', 'Done', '', ''],
    ['TW-0618', '2026-12-10', 'Niamh Duffy', 'Dunleer', 'Aoife McCann', 'Bathroom & shower fitting', '', 450, 'Done', '', ''],
    ['TW-0619', '2026-12-10', 'Saltmarsh Café & Kitchen', 'Dundalk', 'Ciarán Toner', 'Leak & burst pipe repair', 1, 15, 'Done', '2026-12-11', '2026-12-09'],
  ];
  const problems = [[], [], [], [], ['engineer'], ['date'], ['hours'], ['paid']];
  const F = gs.TIDEWELL.field;
  const fieldName = Object.fromEntries(Object.entries(F).map(([k, v]) => [v, k]));
  MESSY.forEach((row, i) => {
    const result = gs.tidyRow(row, LISTS);
    assert.deepEqual(shown(result.values), expected[i], `row ${i + 1}`);
    assert.deepEqual(result.problems.map((p) => fieldName[p.field]), problems[i], `row ${i + 1} problems`);
  });
});

test('problems explain themselves', () => {
  const messages = MESSY.flatMap((row) => gs.tidyRow(row, LISTS).problems.map((p) => p.message));
  assert.deepEqual(messages, [
    '"Pat" is not in the engineer list.',
    'Not a date I can read: "31/11/2026". Type it as dd/mm/yyyy.',
    'Job is done but has no hours.',
    'Paid before the invoice date.',
  ]);
});

test('a job type that could be two things is flagged, not guessed', () => {
  const F = gs.TIDEWELL.field;
  for (const [typed, note] of [
    ['leak in shower', 'Leak & burst pipe repair or Bathroom & shower fitting'],
    ['new boiler + rads', 'Radiators & heating controls or New boiler installation'],
  ]) {
    const row = MESSY[0].slice();
    row[F.jobType] = typed;
    const result = gs.tidyRow(row, LISTS);
    assert.equal(result.values[F.jobType], typed);
    assert.deepEqual(result.problems.map((p) => [p.field, p.message]), [
      [F.jobType, '"' + typed + '" could be ' + note + '. Pick one.'],
    ]);
  }
});

test('tidying is a no-op on clean rows (all 307 sample jobs)', () => {
  for (const j of fixture.jobs) {
    const row = [j.jobNo, j.date, j.customer, j.town, j.engineer, j.jobType, j.hours ?? '', j.materials ?? '', j.status,
      j.invoiced ?? '', j.paid ?? ''];
    const result = gs.tidyRow(row, LISTS);
    assert.deepEqual(result.changes, [], j.jobNo);
    assert.deepEqual(result.problems, [], j.jobNo);
  }
});

test('names: capitals fixed only when typed all one case', () => {
  assert.equal(gs.tidyName('MCCANN'), 'McCann');
  assert.equal(gs.tidyName("o'hare"), "O'Hare");
  assert.equal(gs.tidyName('mary-kate  smyth'), 'Mary-Kate Smyth');
  assert.equal(gs.tidyName('MacDonald'), 'MacDonald');
  assert.equal(gs.tidyName('harbour lettings ltd'), 'Harbour Lettings Ltd');
  assert.equal(gs.tidyName(''), '');
});

test('dates: day first, Irish style, and impossible dates refused', () => {
  const d = (v) => {
    const r = gs.parseDate(v, 2026);
    return r && iso(r);
  };
  assert.equal(d('1/12/26'), '2026-12-01');
  assert.equal(d('01-12-2026'), '2026-12-01');
  assert.equal(d('1.12.2026'), '2026-12-01');
  assert.equal(d('2026-12-01'), '2026-12-01');
  assert.equal(d('1st December'), '2026-12-01');
  assert.equal(d('Dec 1'), '2026-12-01');
  assert.equal(d('1 Sept 2026'), '2026-09-01');
  assert.equal(d('3/4/2026'), '2026-04-03', 'day first: 3 April, never 4 March');
  assert.equal(d('29/02/2026'), null);
  assert.equal(d('32/1/2026'), null);
  assert.equal(d('1 Decembr'), null);
  assert.equal(d('next tuesday'), null);
  assert.equal(d(new Date(2026, 11, 1, 15, 30)), '2026-12-01');
});

test('amounts: euro signs, thousands and decimal commas', () => {
  assert.equal(gs.parseAmount('€1,234.50'), 1234.5);
  assert.equal(gs.parseAmount('38,40'), 38.4);
  assert.equal(gs.parseAmount('1.5h'), 1.5);
  assert.equal(gs.parseAmount('2 hrs'), 2);
  assert.equal(gs.parseAmount(12), 12);
  assert.equal(gs.parseAmount('about 3'), null);
});

test('engineers: full name, first name, a start of 3+ letters or initials, never a guess', () => {
  const e = (v) => gs.matchEngineer(v, LISTS.engineers);
  assert.equal(e('declan hanratty'), 'Declan Hanratty');
  assert.equal(e('CIARAN'), 'Ciarán Toner');
  assert.equal(e('aoi'), 'Aoife McCann');
  assert.equal(e('DH'), 'Declan Hanratty');
  assert.equal(e('de'), null, 'too short to be sure');
  assert.equal(e('Pat'), null);
});

test('towns: county suffix dropped, small typos fixed, ambiguity refused', () => {
  const t = (v) => gs.matchTown(v, LISTS.towns);
  assert.equal(t('Dundalk, Co. Louth'), 'Dundalk');
  assert.equal(t('DROGEDA'), 'Drogheda');
  assert.equal(t('Ardee'), 'Ardee');
  assert.equal(t('Newry'), null);
});

test('job types and statuses from shorthand', () => {
  const j = (v) => gs.matchJobType(v, LISTS.jobTypes);
  assert.equal(j('BS'), 'Boiler service');
  assert.equal(j('annual boiler service'), 'Boiler service');
  assert.equal(j('Burst pipe in attic'), 'Leak & burst pipe repair');
  assert.equal(j('call-out, no hot water'), 'Emergency call-out');
  assert.equal(j('install combi'), 'New boiler installation');
  assert.equal(j('Gas safety cert'), null);
  assert.equal(j('shower install'), 'Bathroom & shower fitting');
  assert.equal(j('bathroom install'), 'Bathroom & shower fitting');
  assert.equal(j('rad service'), 'Radiators & heating controls');
  assert.equal(j('radiator service'), 'Radiators & heating controls');
  assert.equal(j('trv install'), 'Radiators & heating controls');
  assert.equal(j('heating controls service'), 'Radiators & heating controls');
  assert.equal(j('new boiler service'), 'Boiler service');
  assert.equal(j('service on new boiler'), 'Boiler service');
  assert.equal(j('bs'), 'Boiler service');
  assert.equal(j('boiler service'), 'Boiler service');
  assert.equal(j('new boiler'), 'New boiler installation');
  assert.equal(j('boiler install'), 'New boiler installation');
  assert.equal(j('new boiler install'), 'New boiler installation');
  assert.equal(j('boiler fitted'), 'New boiler installation');
  assert.equal(j('leak in shower'), null);
  assert.equal(j('boiler leak'), 'Leak & burst pipe repair');
  const options = (v) => gs.jobTypeCandidates(v, LISTS.jobTypes);
  assert.deepEqual(options('new boiler + rads'), ['Radiators & heating controls', 'New boiler installation']);
  assert.deepEqual(options('new boiler and TRVs'), ['Radiators & heating controls', 'New boiler installation']);
  assert.deepEqual(options('boiler service + bled rads'), ['Radiators & heating controls', 'Boiler service']);
  assert.deepEqual(options('bathroom + new boiler'), ['Bathroom & shower fitting', 'New boiler installation']);
  for (const v of ['new boiler + rads', 'new boiler and TRVs', 'boiler service + bled rads', 'bathroom + new boiler']) {
    assert.equal(j(v), null, v);
  }
  assert.equal(gs.matchStatus('canceled', LISTS.statuses), 'Cancelled');
  assert.equal(gs.matchStatus('maybe', LISTS.statuses), null);
});

test('blank rows are left alone', () => {
  assert.equal(gs.isBlankRow(['', '', null, '  ', '', '', '', '', '', '', '']), true);
  assert.equal(gs.isBlankRow(['', '', 'x', '', '', '', '', '', '', '', '']), false);
});
