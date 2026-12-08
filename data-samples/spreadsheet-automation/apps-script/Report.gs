/**
 * Tidewell tools > Email weekly report (PDF), and the Monday-morning schedule.
 *
 * The email carries the week's summary tab as a PDF, with the headline numbers and the invoices
 * to chase in the body, so the owner can read it on a phone without opening the attachment.
 */

/** Menu action: email the week picked on the Weekly report sheet. */
function emailWeeklyReportFromMenu() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const to = reportRecipient_();
  emailWeeklyReport(ss.getRangeByName(TIDEWELL.names.reportWeek).getValue());
  ss.toast('Weekly report sent to ' + to + '.', 'Tidewell tools');
}

/** Run by the Monday trigger: email last week's report. */
function sendLastWeeksReport() {
  emailWeeklyReport(addDays(weekStart(new Date()), -7));
}

/**
 * Build the week's summary tab, export it as a PDF and email it.
 * @param {Date} week any day in the week to report on
 */
function emailWeeklyReport(week) {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const s = weekSummary_(ss, week);
  const sheet = writeSummaryTab_(ss, s);
  const title = 'Tidewell weekly report: week of ' + formatDay(s.week);
  MailApp.sendEmail({
    to: reportRecipient_(),
    subject: title,
    htmlBody: reportEmailHtml(s),
    attachments: [sheetAsPdf_(ss, sheet).setName(title + '.pdf')],
  });
}

/**
 * Export one tab as a PDF. The spreadsheet export includes every visible tab, so the others are
 * hidden for the moment of the export and shown again afterwards, even if the export fails.
 */
function sheetAsPdf_(ss, sheet) {
  const hidden = ss.getSheets().filter(function (s) { return s.getSheetId() !== sheet.getSheetId() && !s.isSheetHidden(); });
  hidden.forEach(function (s) { s.hideSheet(); });
  try {
    SpreadsheetApp.flush();
    return ss.getAs(MimeType.PDF);
  } finally {
    hidden.forEach(function (s) { s.showSheet(); });
  }
}

/** Who gets the report: the address set from the menu, or else the person running the script. */
function reportRecipient_() {
  const saved = PropertiesService.getDocumentProperties().getProperty(TIDEWELL.reportEmailProperty);
  return saved || Session.getEffectiveUser().getEmail();
}

/** Menu action: set the address the report goes to. */
function setReportEmail() {
  const ui = SpreadsheetApp.getUi();
  const answer = ui.prompt('Weekly report', 'Send the weekly report to which email address?', ui.ButtonSet.OK_CANCEL);
  if (answer.getSelectedButton() !== ui.Button.OK) return;
  const email = answer.getResponseText().trim();
  if (!isEmailAddress(email)) {
    ui.alert('That does not look like an email address: ' + email);
    return;
  }
  PropertiesService.getDocumentProperties().setProperty(TIDEWELL.reportEmailProperty, email);
  SpreadsheetApp.getActiveSpreadsheet().toast('The weekly report will go to ' + email + '.', 'Tidewell tools');
}

/** Menu action: email last week's report every Monday between 8 and 9 in the morning. */
function installMondayEmail() {
  removeTriggers_();
  ScriptApp.newTrigger('sendLastWeeksReport').timeBased().onWeekDay(ScriptApp.WeekDay.MONDAY).atHour(8).create();
  SpreadsheetApp.getActiveSpreadsheet().toast(
    'Last week\'s report will be emailed to ' + reportRecipient_() + ' every Monday between 8:00 and 9:00.', 'Tidewell tools', 8);
}

/** Menu action: stop the Monday email. */
function removeMondayEmail() {
  const removed = removeTriggers_();
  SpreadsheetApp.getActiveSpreadsheet().toast(removed ? 'The Monday email is off.' : 'There was no Monday email set up.', 'Tidewell tools');
}

function removeTriggers_() {
  const mine = ScriptApp.getProjectTriggers().filter(function (t) { return t.getHandlerFunction() === 'sendLastWeeksReport'; });
  mine.forEach(function (t) { ScriptApp.deleteTrigger(t); });
  return mine.length;
}

// ---------------------------------------------------------------------------
// Pure helpers, tested in Node
// ---------------------------------------------------------------------------

function isEmailAddress(s) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(s);
}

function euro(n) {
  const fixed = Math.abs(n).toFixed(2).split('.');
  const whole = fixed[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return (n < 0 ? '-€' : '€') + whole + '.' + fixed[1];
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, function (c) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
  });
}

/** The email body: headline numbers and what to chase. The PDF has the full tables. */
function reportEmailHtml(s) {
  const k = s.kpis;
  const rows = [
    ['Jobs done', String(k.jobsDone)],
    ['Hours on site', String(k.hours)],
    ['Work done (net)', euro(k.net)],
    ['Paid in', euro(k.paidIn)],
    ['Unpaid', euro(k.unpaid)],
    ['Overdue', euro(k.overdue)],
  ];
  const table = rows.map(function (r) {
    return '<tr><td style="padding:4px 16px 4px 0;color:#5a6b85">' + r[0] + '</td><td style="padding:4px 0"><b>' + r[1] + '</b></td></tr>';
  }).join('');
  const chase = s.chase.length
    ? '<p><b>To chase</b></p><ul>' + s.chase.map(function (c) {
      return '<li>' + escapeHtml(c.jobNo) + ', ' + escapeHtml(c.customer) + (c.total === null ? '' : ', ' + euro(c.total)) +
        ': ' + escapeHtml(c.flag) + '</li>';
    }).join('') + '</ul>'
    : '<p>Nothing overdue and nothing waiting for an invoice.</p>';
  return '<div style="font-family:Arial,sans-serif;font-size:14px;color:#33445e">' +
    '<p>Week of ' + formatDay(s.week) + ', figures as of ' + formatDay(s.asOf) + '.</p>' +
    '<table>' + table + '</table>' + chase +
    '<p style="color:#5a6b85">The full report is attached as a PDF.</p></div>';
}
