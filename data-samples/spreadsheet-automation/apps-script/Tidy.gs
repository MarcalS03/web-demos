/**
 * Tidewell tools > Tidy pasted rows.
 *
 * Rows pasted in from a phone note, an email or the booking app skip the sheet's dropdowns, so
 * they arrive as "dec", "BS", "dundalk, co. louth" or "1/12/26". This tidies every typed cell on
 * the Jobs sheet into the form the formulas expect, and highlights anything it cannot fix.
 *
 * The rules are plain functions (tidyRow and its helpers) with no Google services in them, so
 * they are tested in Node (tests/tidy.test.js). tidyPastedRows() is the part that touches the sheet.
 */

/** Menu action: tidy every job row, write back what changed, highlight what needs a person. */
function tidyPastedRows() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sheet = ss.getSheetByName(TIDEWELL.sheets.jobs);
  const first = TIDEWELL.jobs.firstRow;
  const last = sheet.getLastRow();
  if (last < first) {
    ss.toast('There are no jobs to tidy yet.', 'Tidewell tools');
    return;
  }
  const lists = readLists_(ss);
  const range = sheet.getRange(first, 1, last - first + 1, TIDEWELL.jobs.inputColumns);
  const rows = range.getValues();
  const backgrounds = range.getBackgrounds();
  const notes = range.getNotes();

  let fixes = 0;
  let rowsWithProblems = 0;
  const tidied = rows.map(function (row, i) {
    if (isBlankRow(row)) return row;
    const result = tidyRow(row, lists);
    fixes += result.changes.length;
    if (result.problems.length) rowsWithProblems += 1;
    for (let c = 0; c < row.length; c++) {
      const problem = result.problems.filter(function (p) { return p.field === c; });
      backgrounds[i][c] = problem.length ? TIDEWELL.colours.problem : null;
      notes[i][c] = problem.map(function (p) { return p.message; }).join('\n');
    }
    return result.values;
  });

  range.setValues(tidied);
  range.setBackgrounds(backgrounds);
  range.setNotes(notes);
  ss.toast(
    fixes + ' fixes made. ' +
      (rowsWithProblems ? rowsWithProblems + ' row(s) need a look: see the red cells and their notes.' : 'Nothing left to check.'),
    'Tidewell tools',
    8
  );
}

/** The dropdown lists, read from the workbook's named ranges. */
function readLists_(ss) {
  const n = TIDEWELL.names;
  const column = function (name) {
    return ss.getRangeByName(name).getValues().map(function (r) { return r[0]; }).filter(String);
  };
  return {
    engineers: column(n.engineers),
    towns: column(n.towns),
    jobTypes: column(n.priceJobType),
    statuses: column(n.statuses),
    year: new Date().getFullYear(),
  };
}

// ---------------------------------------------------------------------------
// Pure rules, tested in Node
// ---------------------------------------------------------------------------

/**
 * Tidy one row of typed values.
 * @param {Array} row the 11 typed cells, as getValues() returns them
 * @param {{engineers: string[], towns: string[], jobTypes: string[], statuses: string[], year: number}} lists
 * @return {{values: Array, changes: Array<{field: number, from: *, to: *}>, problems: Array<{field: number, message: string}>}}
 */
function tidyRow(row, lists) {
  const f = TIDEWELL.field;
  const values = row.slice();
  const changes = [];
  const problems = [];
  // Store the tidy value; count it as a fix only if it reads differently ("1" -> 1 is not a fix).
  const set = function (field, value) {
    if (sameValue(values[field], value)) return;
    if (!sameText_(values[field], value)) changes.push({ field: field, from: values[field], to: value });
    values[field] = value;
  };
  const problem = function (field, message) { problems.push({ field: field, message: message }); };

  // Job number: "tw 412" or "tw-412" becomes "TW-0412".
  const jobNo = cleanSpaces(values[f.jobNo]);
  const m = /^tw[\s\-]*(\d{1,4})$/i.exec(jobNo);
  if (m) set(f.jobNo, 'TW-' + ('0000' + m[1]).slice(-4));
  else if (jobNo === '') problem(f.jobNo, 'Job number is missing.');
  else set(f.jobNo, jobNo.toUpperCase());

  for (const field of [f.date, f.invoiced, f.paid]) {
    if (isEmpty(values[field])) {
      set(field, '');
      continue;
    }
    const d = parseDate(values[field], lists.year);
    if (d) set(field, d);
    else problem(field, 'Not a date I can read: "' + values[field] + '". Type it as dd/mm/yyyy.');
  }
  if (isEmpty(values[f.date])) problem(f.date, 'Date is missing.');

  set(f.customer, tidyName(values[f.customer]));

  const listFields = [
    [f.town, lists.towns, matchTown, 'town'],
    [f.engineer, lists.engineers, matchEngineer, 'engineer'],
    [f.jobType, lists.jobTypes, matchJobType, 'job type'],
    [f.status, lists.statuses, matchStatus, 'status'],
  ];
  for (const [field, list, matcher, label] of listFields) {
    if (isEmpty(values[field])) {
      problem(field, capitalise(label) + ' is missing.');
      continue;
    }
    const hit = matcher(values[field], list);
    const options = field === f.jobType ? jobTypeCandidates(values[field], list) : [];
    if (hit) set(field, hit);
    else if (options.length > 1) problem(field, '"' + values[field] + '" could be ' + options.join(' or ') + '. Pick one.');
    else problem(field, '"' + values[field] + '" is not in the ' + label + ' list.');
  }

  for (const [field, label] of [[f.hours, 'Hours'], [f.materials, 'Materials']]) {
    if (isEmpty(values[field])) {
      set(field, '');
      continue;
    }
    const n = parseAmount(values[field]);
    if (n === null || n < 0) problem(field, label + ' should be a number: "' + values[field] + '".');
    else set(field, n);
  }

  if (values[f.status] === 'Done' && isEmpty(values[f.hours])) problem(f.hours, 'Job is done but has no hours.');
  if (values[f.paid] instanceof Date) {
    if (!(values[f.invoiced] instanceof Date)) problem(f.paid, 'Paid date but no invoice date.');
    else if (values[f.paid] < values[f.invoiced]) problem(f.paid, 'Paid before the invoice date.');
  }
  return { values: values, changes: changes, problems: problems };
}

function isEmpty(v) {
  return v === null || v === undefined || (typeof v === 'string' && v.trim() === '');
}

function isBlankRow(row) {
  return row.every(isEmpty);
}

function sameValue(a, b) {
  if (a instanceof Date && b instanceof Date) return a.getTime() === b.getTime();
  return a === b;
}

function sameText_(a, b) {
  return typeof b === 'number' && typeof a === 'string' && a.trim() === String(b);
}

function cleanSpaces(v) {
  return isEmpty(v) ? '' : String(v).replace(/\s+/g, ' ').trim();
}

function capitalise(s) {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/** Lower case, no accents, punctuation as spaces, "&" as "and". Used only for matching. */
function matchKey(v) {
  return cleanSpaces(v)
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/&/g, ' and ')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

/**
 * Fix the capitals of a name typed all in lower or upper case: "seán o'neill" -> "Seán O'Neill",
 * "MCCANN" -> "McCann". Names already in mixed case are left alone ("MacDonald" stays).
 */
function tidyName(v) {
  const s = cleanSpaces(v);
  if (s === '' || (s !== s.toLowerCase() && s !== s.toUpperCase())) return s;
  return s
    .toLowerCase()
    .split(' ')
    .map(function (word) {
      let w = word.replace(/(^|[-'’])(\p{L})/gu, function (_, sep, ch) { return sep + ch.toUpperCase(); });
      if (/^Mc\p{L}/u.test(w)) w = 'Mc' + w.charAt(2).toUpperCase() + w.slice(3);
      if (w === 'Ltd' || w === 'Ltd.') return 'Ltd';
      return w;
    })
    .join(' ');
}

function matchExact_(v, list) {
  const key = matchKey(v);
  return list.find(function (item) { return matchKey(item) === key; }) || null;
}

/** "dundalk", "DUNDALK", "Dundalk, Co. Louth" and "Dundlak" all become "Dundalk". */
function matchTown(v, towns) {
  const key = matchKey(v).replace(/\b(co|county) louth\b/g, '').trim();
  const exact = towns.find(function (t) { return matchKey(t) === key; });
  if (exact) return exact;
  const close = towns.filter(function (t) { return key.length >= 5 && editDistance(matchKey(t), key) <= 2; });
  return close.length === 1 ? close[0] : null;
}

/** Full name, first name, a first-name start of 3+ letters ("dec") or initials ("CT"). */
function matchEngineer(v, engineers) {
  const exact = matchExact_(v, engineers);
  if (exact) return exact;
  const key = matchKey(v);
  const hits = engineers.filter(function (name) {
    const parts = matchKey(name).split(' ');
    const initials = parts.map(function (p) { return p.charAt(0); }).join('');
    return key === initials || (key.length >= 3 && parts[0].indexOf(key) === 0);
  });
  return hits.length === 1 ? hits[0] : null;
}

/** The list entry itself, or the one job type the shorthand points to (null if none or several). */
function matchJobType(v, jobTypes) {
  const candidates = jobTypeCandidates(v, jobTypes);
  return candidates.length === 1 ? candidates[0] : null;
}

/**
 * Every job type the typed text could mean: one per thing named (shower, radiator, leak,
 * boiler...). Service or install words pick the boiler job type, and count as boiler work
 * only when a boiler is named or nothing else is.
 */
function jobTypeCandidates(v, jobTypes) {
  const exact = matchExact_(v, jobTypes);
  if (exact) return [exact];
  const key = ' ' + matchKey(v);
  const has = function (word) { return key.indexOf(' ' + word) !== -1; };
  const k = TIDEWELL.jobTypeKeywords;
  const found = [];
  for (const [word, jobType] of k.objects) {
    if (has(word) && found.indexOf(jobType) === -1) found.push(jobType);
  }
  if (k.boiler.some(has) || !found.length) {
    if (k.service.words.some(has)) found.push(k.service.jobType);
    else if (k.install.words.some(has)) found.push(k.install.jobType);
  }
  return found.filter(function (jobType) { return jobTypes.indexOf(jobType) !== -1; });
}

function matchStatus(v, statuses) {
  const exact = matchExact_(v, statuses);
  if (exact) return exact;
  const hit = TIDEWELL.statusWords[matchKey(v)];
  return hit && statuses.indexOf(hit) !== -1 ? hit : null;
}

const MONTHS_ = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october',
  'november', 'december'];

/**
 * Read a typed date, day first as in Ireland. Accepts a real date, 1/12/26, 01-12-2026,
 * 2026-12-01, 1 Dec 2026, 1st December and Dec 1. A date with no year gets the given year.
 * Returns a Date at midnight, or null if the text is not a real calendar date.
 */
function parseDate(v, year) {
  if (v instanceof Date) return isNaN(v) ? null : new Date(v.getFullYear(), v.getMonth(), v.getDate());
  const s = cleanSpaces(v).toLowerCase().replace(/(\d)(st|nd|rd|th)\b/g, '$1').replace(/,/g, ' ').replace(/\s+/g, ' ');
  let d, m, y;
  let r;
  if ((r = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s))) {
    [y, m, d] = [+r[1], +r[2], +r[3]];
  } else if ((r = /^(\d{1,2})[\/.\-](\d{1,2})(?:[\/.\-](\d{2}|\d{4}))?$/.exec(s))) {
    [d, m, y] = [+r[1], +r[2], r[3] ? +r[3] : year];
  } else if ((r = /^(\d{1,2})[ \-]?([a-z]{3,9})\.?(?:[ \-](\d{2}|\d{4}))?$/.exec(s))) {
    [d, m, y] = [+r[1], monthNumber_(r[2]), r[3] ? +r[3] : year];
  } else if ((r = /^([a-z]{3,9})\.? (\d{1,2})(?: (\d{2}|\d{4}))?$/.exec(s))) {
    [d, m, y] = [+r[2], monthNumber_(r[1]), r[3] ? +r[3] : year];
  } else {
    return null;
  }
  if (y < 100) y += 2000;
  if (!m) return null;
  const date = new Date(y, m - 1, d);
  return date.getFullYear() === y && date.getMonth() === m - 1 && date.getDate() === d ? date : null;
}

/** 1-12 for a month name or its three-letter short form ("sept" too); 0 if it is not one. */
function monthNumber_(word) {
  return MONTHS_.findIndex(function (name) {
    return word === name || word === name.slice(0, 3) || (word === 'sept' && name === 'september');
  }) + 1;
}

/** "€1,234.50", "38,40", "1.5h", "2 hrs" -> a number; null if it is not one. */
function parseAmount(v) {
  if (typeof v === 'number') return v;
  let s = cleanSpaces(v).toLowerCase().replace(/€|eur|hours?|hrs?|h$/g, '').replace(/\s/g, '');
  if (/^\d{1,3}(,\d{3})+(\.\d+)?$/.test(s)) s = s.replace(/,/g, ''); // 1,234.50
  else if (/^\d+,\d{1,2}$/.test(s)) s = s.replace(',', '.'); // 38,40
  return /^\d+(\.\d+)?$/.test(s) ? Number(s) : null;
}

/** Levenshtein distance, for typos in town names. */
function editDistance(a, b) {
  const prev = Array.from({ length: b.length + 1 }, function (_, j) { return j; });
  for (let i = 1; i <= a.length; i++) {
    let diag = prev[0];
    prev[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const up = prev[j];
      prev[j] = Math.min(prev[j] + 1, prev[j - 1] + 1, diag + (a[i - 1] === b[j - 1] ? 0 : 1));
      diag = up;
    }
  }
  return prev[b.length];
}
