# Spreadsheet automation in Excel and Google Sheets

A small plumbing firm keeps its jobs in a spreadsheet and spends Monday morning working out who owes what.
This sample turns that sheet into one that does its own sums: the office types a job, Excel formulas price it, flag the unpaid invoice and fill in a weekly report.
For the Google Sheets version, an Apps Script menu tidies rows pasted in from elsewhere, builds a weekly summary tab and emails it as a PDF every Monday.

**Tidewell Plumbing & Heating is a fictional business, and all of the data here is synthetic.**
It is the same made-up Dundalk plumber as the [trades demo website](../../trades/), and every job comes from a seeded generator described below.

**Workbook:** [`tidewell-job-tracker.xlsx`](tidewell-job-tracker.xlsx).
**Apps Script:** [`apps-script/`](apps-script/).
**Web preview:** [`index.html`](index.html), which shows the workbook's report in a browser and runs the real `Tidy.gs` on sample rows.

![Fiverr gallery image: the workbook's weekly report next to the Tidewell tools menu](../../fiverr-gallery/data/spreadsheet-automation.png)

## The business problem

Tidewell has three engineers and one office.
Every visit is a row in a spreadsheet: date, customer, town, engineer, job type, hours, materials, status, and the dates it was invoiced and paid.
The owner wants the same answers every Monday:

1. How much work did we do last week, and who did it?
2. Which invoices are overdue, and by how long?
3. Which finished jobs have not been invoiced yet?
4. How does this week compare with the last few?

Before, that meant copying rows into a second sheet, pricing each job by hand from the price list and scrolling for blank "Invoiced" cells.
Mistakes crept in: a typo in a job type, an old price, an invoice nobody sent.

## The approach

### The Excel workbook

[`tidewell-job-tracker.xlsx`](tidewell-job-tracker.xlsx) has five sheets, and every number on the report is a live formula.

| Sheet | What it does |
| --- | --- |
| Start here | What each sheet is for and how to use it, in plain words. |
| Weekly report | Pick a week from a dropdown and the whole sheet recalculates: eight headline numbers, a table by engineer, a table by job type, unpaid invoices by age, the last 8 weeks, and a chart. |
| Jobs | The job log, one row per visit. The office types columns A to K; columns L to R are formulas that work out the week, the price, VAT, the due date, days overdue and a payment flag. |
| Price list | Fixed fee, hours included and hourly rate for each job type. Change a price here and every job re-prices itself. |
| Settings | VAT rate, payment terms, how soon a job must be invoiced, and the lists behind the dropdowns. |

The formulas a buyer would ask for:

- **XLOOKUP** prices each job from the Price list: `fixed fee + extra hours x hourly rate + materials`.
  Excel 2021, Microsoft 365 and Google Sheets all have XLOOKUP; for Excel 2019 or older the same lookup is `INDEX(PriceFixed, MATCH($F5, PriceJobType, 0))`.
- **SUMIFS and COUNTIFS** over named ranges (`JobNet`, `JobWeek`, `JobEngineer` and so on) build every table on the report, so a formula reads like a sentence: `=SUMIFS(JobNet,JobWeek,ReportWeek,JobEngineer,$B10)`.
- **Dropdowns (data validation)** for the week picker, engineer, town, job type and status, plus checks that reject a duplicate job number, hours outside 0 to 16, a negative materials cost and a paid date before the invoice date.
- **Conditional formatting** turns a row red when its invoice is overdue and orange when finished work has not been invoiced, and draws data bars in the report tables.
- **A self-updating report**: payment flags are worked out "as of" the end of the picked week, or today if that is earlier (`=MIN(ReportWeek+6,TODAY())`), so the same file answers "what did last Monday look like?" and "what do we chase today?".

The Jobs sheet has room for 1,000 jobs, with every formula already filled down, so the office only ever types.

### The Google Sheets version

The same workbook imported into Google Sheets keeps its formulas, and five Apps Script files add a **Tidewell tools** menu:

| Menu item | What it does |
| --- | --- |
| Tidy pasted rows | Rows pasted from a phone note or the booking app skip the dropdowns, so they arrive as "dec", "BS", "dundalk, co. louth" or "1/12/26". This fixes names, towns, job types, statuses, dates and amounts into the form the formulas expect, and highlights anything it cannot fix in red with a note saying why. |
| Build weekly summary tab | Writes the picked week's figures to a new tab ("Week of 30 Nov 2026") as plain values, so the record stays fixed when the job log changes. |
| Email weekly report (PDF) | Builds that tab, exports only it as a PDF and emails it with the headline numbers and the invoices to chase in the body. |
| Set who gets the report… | Stores the recipient's address for this spreadsheet. |
| Send every Monday at 8:00 / Stop the Monday email | Adds or removes a time-driven trigger that emails the previous week's report. |

The matching rules are forgiving where it is safe and strict where it is not.
"dec" becomes Declan Hanratty and "Dundlak" becomes Dundalk, but "Pat" (no such engineer), 31/11/2026 (no such date), a finished job with no hours and a payment dated before its invoice are flagged for a person, not guessed.

## Results

For the week of Monday 30 November 2026, with figures as of Sunday 6 December, the Weekly report shows:

| Figure | Value |
| --- | --- |
| Jobs done | 22 |
| Hours on site | 54.25 |
| Work done (net of VAT) | €7,734.58 |
| Invoiced (including VAT) | €8,609.01 |
| Paid in | €10,444.42 |
| Unpaid | €8,990.42 across 28 invoices |
| Overdue | €1,415.38 across 8 invoices, the oldest 37 days late |
| Jobs to invoice | 2 (TW-0511 and TW-0517, both finished in mid-November) |

Four of the eight overdue invoices belong to one customer, Harbour Lettings Ltd, a letting agent that pays at 28 to 50 days on 14-day terms.
That is the kind of pattern the owner only notices once the sheet lists it every week.

What the buyer gets from this is time and fewer misses: the Monday report takes a dropdown click (or arrives by email), new jobs price themselves, and a forgotten invoice turns orange once the job is more than two days old.

![Web preview of the Weekly report sheet](screenshots/weekly-report-preview.png)

*Web preview of the Weekly report sheet, rendered in a browser from the build's data. It is not an Excel screenshot.*

![Web preview of the Jobs sheet, filtered to the jobs that need action](screenshots/jobs-needs-action.png)

*Web preview of the Jobs sheet, filtered to the rows that need action. Columns L to R are formulas in the workbook.*

![Web preview of Tidy pasted rows running on eight messy rows](screenshots/tidy-pasted-rows.png)

*The real `Tidy.gs` running in a browser on [`data/messy-rows-to-paste.csv`](data/messy-rows-to-paste.csv). The menu on the left is an illustration of the one `onOpen()` adds, not a Google Sheets screenshot.*

## The data

[`tracker/generate.py`](tracker/generate.py) makes 307 jobs from 7 September to 11 December 2026 with a fixed seed (2026), so every build is identical.
283 are done, 15 are booked for 7 to 11 December (the story's "today" is Monday 7 December 2026), and 9 were cancelled.
Each engineer has their own mix of work, most customers pay within a few days, and a few things are planted for the sheet to catch: the slow-paying letting agent, two November jobs the office forgot to invoice, and a run of jobs finished too recently to invoice yet.

[`data/messy-rows-to-paste.csv`](data/messy-rows-to-paste.csv) holds eight rows typed the way they arrive from outside the sheet, for trying Tidy pasted rows.
Four can be fixed automatically and four need a person.

## How it is checked

Nothing here was checked by opening Excel.
The workbook's formulas are recalculated in Python with the [formulas](https://pypi.org/project/formulas/) library and compared, cell by cell, with an independent plain-Python calculation of the same business rules ([`tracker/reference.py`](tracker/reference.py)).

```bash
.venv/bin/python -m pytest                      # about 3 minutes: the formula tests recalculate the workbook
node --test "apps-script/tests/*.test.js"       # under a second, no npm packages needed
```

- **Formula tests** ([`tests/test_formulas.py`](tests/test_formulas.py)) recalculate the workbook and check every report cell and every formula cell on the Jobs sheet against the reference, for the default week, two other weeks and the current week (where `TODAY()` matters).
  They also change a price on the Price list and type a new job into the next empty row, and check that both flow through to the report.
- **Workbook tests** ([`tests/test_workbook.py`](tests/test_workbook.py)) check the structure a buyer relies on: named ranges, XLOOKUP, formulas filled down all 1,000 rows, dropdowns, conditional formatting, the chart's data range, frozen panes and the print setup.
  They also check that the committed workbook, fixture and preview data are exactly what `build.py` produces, byte for byte.
- **Reference tests** ([`tests/test_reference.py`](tests/test_reference.py)) check prices worked by hand, Excel's rounding (half away from zero, unlike Python's `round`), payment flags, and that every table adds up to the headline numbers in every week of the season.
- **Apps Script tests** ([`apps-script/tests/`](apps-script/tests/)) load the `.gs` files into Node.
  `summary.test.js` checks that `summariseWeek` matches the workbook's figures to the cent for all 14 weeks, using a fixture the Python build writes.
  `tidy.test.js` checks every rule on the messy rows, and that the 307 clean rows come through untouched.
  `menu-actions.test.js` runs each menu item against an in-memory fake of `SpreadsheetApp`, `MailApp`, `PropertiesService` and `ScriptApp`: what it writes, what it emails, which tabs are in the PDF and which triggers exist.

So the Excel formulas, the Python reference and the Apps Script code all agree on every week.

`python build.py --check` runs the same recalculation outside the tests and prints the result.

## Tools

- Python 3.11+ with [openpyxl](https://openpyxl.readthedocs.io/) to write the workbook and [formulas](https://pypi.org/project/formulas/) to recalculate it.
- [pytest](https://pytest.org/) and [Ruff](https://docs.astral.sh/ruff/) for tests and linting.
- Google Apps Script (V8), tested with Node.js's built-in test runner, so there is no `package.json` and nothing to install.
- The web preview is plain HTML, CSS and JavaScript with no build step.
  It loads `Config.gs`, `Tidy.gs` and `Summary.gs` as they are and runs them in the browser.

## Reproduce it

From this folder:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt   # or requirements.txt to build without tests

.venv/bin/python build.py            # writes the workbook, the Apps Script fixture and preview/data.js
.venv/bin/python build.py --check    # also recalculates every formula and compares (about a minute)
.venv/bin/python -m pytest           # Python tests
.venv/bin/ruff check .               # lint
node --test "apps-script/tests/*.test.js"
```

`build.py` prints the default week's summary when it finishes: 22 jobs, 54.25 hours, €7,734.58 net, €1,415.38 overdue, 2 to invoice.
To open the web preview as it appears on GitHub Pages, serve the repository root (`python3 -m http.server 8000`) and open <http://localhost:8000/data-samples/spreadsheet-automation/>.

## Google Sheets version

Setup takes about five minutes and needs a Google account.

1. In Google Drive, upload `tidewell-job-tracker.xlsx` and open it with Google Sheets, or use **File > Import** in a new spreadsheet and choose "Replace spreadsheet".
2. In **File > Settings**, set the locale to **Ireland** and the time zone to **(GMT+00:00) Dublin**, so dates read day first and the Monday email goes out at 8:00 Irish time.
3. Open **Extensions > Apps Script**.
   Delete the starter `Code.gs`, then add five script files with the same names and contents as the ones in [`apps-script/`](apps-script/): `Config.gs`, `Tidy.gs`, `Summary.gs`, `Report.gs` and `Menu.gs`.
4. In **Project Settings**, tick "Show appsscript.json manifest file in editor", then replace its contents with [`apps-script/appsscript.json`](apps-script/appsscript.json).
5. Save, go back to the spreadsheet and reload it.
   The **Tidewell tools** menu appears next to Help.
6. The first time you use a menu item, Google asks you to authorise the script.
   It asks to see and edit this spreadsheet only (the `@OnlyCurrentDoc` line in `Menu.gs`), to send email as you, and to run while you are away (for the Monday email).
7. Choose **Tidewell tools > Set who gets the report…**, enter an address, then **Send every Monday at 8:00**.

To try the tidy rules, paste the rows of [`data/messy-rows-to-paste.csv`](data/messy-rows-to-paste.csv) (without the header) under the last job on the Jobs sheet and choose **Tidy pasted rows**.

If you move a column on the Jobs sheet, change the matching number in `Config.gs`; every other file reads the layout from there.

What the tests do not cover: the real Google side.
The menu appearing, the PDF export, sending mail and the trigger firing can only be checked in a live spreadsheet, and the Node tests use a fake of those services instead.
Google Sheets also draws the imported chart and data bars slightly differently from Excel.

## Assumptions and limits

- Prices are ex VAT at the Irish 13.5% reduced rate for repair and maintenance work.
  The prices themselves are made up for the story.
- An invoice is due 14 days after it is sent, and finished work counts as "to invoice" after 2 days; both are on the Settings sheet.
- A week runs Monday to Sunday, and a job counts in the week of its visit date.
- Payment is one payment per invoice, with no part payments.
- Bathroom fitting is priced by the hour only, so its row on the Price list has no fixed fee.
- The workbook is built for Excel 2021 or Microsoft 365 (for XLOOKUP) and Google Sheets.

## Files

```text
spreadsheet-automation/
├── tidewell-job-tracker.xlsx   the deliverable workbook (built by build.py)
├── build.py                    builds the workbook, the Apps Script test fixture and the preview data
├── tracker/                    business rules, data generator, workbook builder, reference calculation,
│                               headless recalculation (evaluate.py) and exports for the other parts
├── tests/                      pytest: formulas, workbook structure, reference calculation
├── apps-script/                Config.gs, Tidy.gs, Summary.gs, Report.gs, Menu.gs, appsscript.json
│   └── tests/                  node --test: summaries, tidy rules, menu actions on a fake spreadsheet
├── data/                       messy-rows-to-paste.csv for trying Tidy pasted rows
├── index.html, preview/        the web preview (preview/data.js is generated)
├── screenshots/                web preview screenshots used in this README
├── gallery/                    compose.html and render.sh for the Fiverr gallery image and screenshots
├── requirements.txt            openpyxl and formulas
└── requirements-dev.txt        plus pytest and Ruff
```

## Fiverr gallery image

[`../../fiverr-gallery/data/spreadsheet-automation.png`](../../fiverr-gallery/data/spreadsheet-automation.png) is a 1280x769 image for the spreadsheet automation gig.
It is a drawing of the Weekly report sheet beside the Tidewell tools menu, not a screenshot of Excel or Google Sheets.
Its numbers are worked out by the sample's own `Summary.gs` from the build's data, and the formula shown is read from the workbook.
It has no contact details, URLs or prices.
To rebuild it and the screenshots above, run `python build.py` and then `gallery/render.sh` (it needs Node.js for [chrome-devtools-axi](https://www.npmjs.com/package/chrome-devtools-axi)).

## Credits

The web preview uses the [Inter](https://github.com/rsms/inter) and [Plus Jakarta Sans](https://github.com/tokotype/PlusJakartaSans) typefaces under the SIL Open Font License 1.1; the license texts ship next to the font files in [`preview/fonts/`](preview/fonts/).
The gallery caption uses [Manrope](https://github.com/googlefonts/manrope) from the portfolio hub.
