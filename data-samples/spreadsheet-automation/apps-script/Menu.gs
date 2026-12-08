/**
 * @OnlyCurrentDoc
 *
 * Tidewell tools: Google Apps Script for the Tidewell job tracker in Google Sheets.
 * The annotation above limits the script to this one spreadsheet: it cannot open any other file.
 *
 * Setup: see the "Google Sheets version" section of the sample's README.
 */

/** Runs when the spreadsheet opens: adds the Tidewell tools menu. */
function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('Tidewell tools')
    .addItem('Tidy pasted rows', 'tidyPastedRows')
    .addItem('Build weekly summary tab', 'buildWeeklySummaryFromMenu')
    .addItem('Email weekly report (PDF)', 'emailWeeklyReportFromMenu')
    .addSeparator()
    .addItem('Set who gets the report…', 'setReportEmail')
    .addItem('Send every Monday at 8:00', 'installMondayEmail')
    .addItem('Stop the Monday email', 'removeMondayEmail')
    .addToUi();
}
