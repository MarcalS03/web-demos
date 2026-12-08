// Loads the Apps Script files the way Apps Script runs them: every .gs file shares one global
// scope. The files are joined into one function body, so a test gets back every top-level
// function and constant. Google services (SpreadsheetApp, MailApp...) do not exist in Node; tests
// that reach them pass fakes in `services`.
'use strict';

const fs = require('node:fs');
const path = require('node:path');

// Apps Script runs in the script's time zone (appsscript.json). Pin it so date maths is tested
// across the October clock change exactly as it runs in Dublin.
process.env.TZ = 'Europe/Dublin';

const DIR = path.join(__dirname, '..');
const FILES = ['Config.gs', 'Tidy.gs', 'Summary.gs', 'Report.gs', 'Menu.gs'];
const SERVICES = ['SpreadsheetApp', 'MailApp', 'PropertiesService', 'Session', 'ScriptApp', 'MimeType'];

function loadGs(services = {}) {
  const code = FILES.map((f) => `// ---- ${f}\n` + fs.readFileSync(path.join(DIR, f), 'utf8')).join('\n');
  const names = [...code.matchAll(/^(?:function|const)\s+([A-Za-z_$][\w$]*)/gm)].map((m) => m[1]);
  const body = `${code}\nreturn { ${names.join(', ')} };`;
  // eslint-disable-next-line no-new-func
  return new Function(...SERVICES, body)(...SERVICES.map((s) => services[s]));
}

/** "2026-11-30" -> a Date at local midnight, as a date cell reads in Apps Script. */
function day(isoDate) {
  if (!isoDate) return null;
  const [y, m, d] = isoDate.split('-').map(Number);
  return new Date(y, m - 1, d);
}

function iso(date) {
  const pad = (n) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function readFixture() {
  const data = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'autumn-2026.json'), 'utf8'));
  data.jobs = data.jobs.map((j) => ({ ...j, date: day(j.date), invoiced: day(j.invoiced), paid: day(j.paid) }));
  return data;
}

module.exports = { loadGs, day, iso, readFixture, FILES };
