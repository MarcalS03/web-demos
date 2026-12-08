# Data cleaning and report automation in Python

A small trades business keeps its jobs, invoices and payments in four different tools, and none of them agree.
This sample is a Python pipeline that merges and cleans those exports with one command, flags what it cannot fix, and writes a tidy dataset plus a monthly report in Excel and as a web page.

**Tidewell Plumbing & Heating is a fictional business, and all of the data here is synthetic.**
It is the same made-up Dundalk plumber as the [trades demo website](../../trades/), and the data comes from a seeded generator described below.

**Report:** [`report/index.html`](report/index.html) (web page) and [`report/tidewell-report-2026-11.xlsx`](report/tidewell-report-2026-11.xlsx) (Excel).

![Fiverr gallery image: the messy office spreadsheet next to the generated report](../../fiverr-gallery/data/data-cleaning-automation.png)

## The business question

Tidewell has three engineers and one office.
Jobs were kept in a shared Excel sheet until 1 September 2026 and in a booking app after that.
Invoices come out of accounting software, and payments land in the bank.

The owner wants to know, every month:

1. How many jobs did we do, and how much did we bill?
2. Who still owes us money, and for how long?
3. Which kinds of work bring in the money?
4. Do customers come back?
5. Is money slipping through: jobs never invoiced, payments nobody matched, amounts typed wrong?

Answering that by hand means a day of copy-paste, because the four exports do not line up.

## The data

Four exports covering June to November 2026, in [`data/raw/`](data/raw/):

| File | From | Rows | What is wrong with it |
| --- | --- | --- | --- |
| `jobs_jun-aug_office-spreadsheet.xlsx` | Shared Excel sheet | 189 | A title row above the header, month separator rows, blank rows, copy-pasted duplicates, dates typed five ways ("1st June", "1/6/26", "4 Jun 2026", real date cells), free-text job types ("BS", "rads bled + TRVs"), cancellations written into the job text, few Eircodes |
| `jobs_sep-nov_booking-app.csv` | Booking app | 250 | Different column names from the sheet, jobs exported twice, "Other" job types with the real job in the notes, and the switch-over week typed into both tools |
| `invoices_accounting-export.csv` | Accounting software | 373 | Amounts as `€1,234.50`, `1.234,50` or `1234.5`, VAT rates as `13.5%`, `0.135` or `13.5% incl.`, rows with only a net or only a total, sterling invoices with a blank currency, invoices exported twice, voided and re-issued invoices, free-text job references, one amount keyed with an extra zero |
| `bank_payments.csv` | Bank statement | 355 | The invoice number written four ways or missing, payments the bookkeeper never ticked off, and money in that is not from customers |

Across all four, customer names and addresses are typed inconsistently: capitals, typos, "Murphy, Mary", "Mrs", initials, missing accents, "Rd" for "Road", towns spelt "DUNDALK", "Dundalk, Co. Louth" or "Dundlak".

### How the data was made

[`generate_data.py`](generate_data.py) builds the data in two steps (the code is in [`tidewell/synthetic.py`](tidewell/synthetic.py)):

1. It simulates six months of the business as clean ground truth: 298 customers (households, a letting agent with six properties, a café and a guesthouse), 412 jobs with seasonal patterns and a November cold snap, 369 invoices at the prices on the Tidewell website, and the payments that reached the bank.
2. It writes that truth out the way each tool would and injects mess at documented rates.
   Every kind of mess and its rate is listed in the `MESS` table at the top of `synthetic.py`, along with a few deliberate one-off problems (six jobs never invoiced, one amount typo, two re-issued invoices, two untraceable payments).

The seed is fixed (`--seed 2026`), so the same files come out byte for byte every time.
A test checks that the committed files are exactly what the seed produces.

## The approach

`python clean.py` runs six steps (the code is in [`tidewell/`](tidewell/)):

1. **Load** each export and map its columns onto one shared layout. Title, separator and blank rows are dropped and logged.
2. **Clean** each field with small, separately tested rules ([`rules.py`](tidewell/rules.py)): day-first dates in any format, names, addresses, towns, Eircodes and UK postcodes, money in any format, VAT rates, and free-text job types mapped to the six services on the website.
   Net, VAT and total are rebuilt from whichever of them is present, and a VAT figure that does not add up is recalculated from the total.
   Sterling invoices (jobs in Newry, over the border) are converted to euro at a monthly rate set in [`config.py`](tidewell/config.py).
3. **De-duplicate and match customers** ([`customers.py`](tidewell/customers.py)).
   Exact repeats and switch-over-week double entries are removed.
   Records belong to the same customer when they share an Eircode, or the same house number and street, and the names are compatible (typos, initials and missing accents allowed).
   The name alone is never enough, so two different people called Mary Murphy stay separate; businesses are the exception and match on their name at every property.
4. **Link** every invoice to its job ([`invoices.py`](tidewell/invoices.py)) by the booking-app job number, or by customer, date and job type, using any date or name in a free-text reference.
   Then every bank payment is matched to its invoice ([`payments.py`](tidewell/payments.py)) by invoice number, or by amount and surname.
5. **Flag** what a person has to decide, without guessing: finished jobs with no invoice, amounts far outside the normal range for the job type (held out of the totals until confirmed), payments that do not match their invoice, payments that match no invoice (with the likely invoice named), and records with no job type or town.
6. **Report** ([`metrics.py`](tidewell/metrics.py), [`report_html.py`](tidewell/report_html.py), [`report_excel.py`](tidewell/report_excel.py)): the tidy tables, the issues list, and the monthly report as a web page and an Excel workbook.

Every fix and every flag is written to an issue log with the file and row it came from, so each number in the report can be traced back to the raw exports.

## Key findings for November 2026

- **Busiest month of the six:** 85 jobs completed, up 29% on October's 66, driven by autumn boiler services and a cold snap in the third week (24 jobs).
- **Revenue down 9%:** €33,848 ex VAT against €37,116 in October, from 85 invoices averaging €398.
  One November invoice reads €42,000 for an en-suite (the bank shows €4,200 paid), so it is held out of the totals until the office confirms it; the real figure would add roughly €3,700 back.
- **Six new boiler installs brought in 56% of November's revenue** (€19,031); 25 boiler services brought in €2,645.
- **€13,430 is owed** across 17 unpaid invoices; €5,300 of it is more than 60 days overdue, the oldest from June.
- **Money slipping through:** 6 finished jobs were never invoiced (about €660 at typical prices, plus one job with no type to price), and 2 bank payments match no invoice. Each of those payments has a likely invoice named, so nobody gets chased for a bill they have already paid.
- **Customers who come back:** 58 of 278 customers booked more than once since June and brought in 40% of revenue, led by a letting agent with 20 jobs across its properties.
- **Data quality:** 36% of the 1,167 raw rows were ready to use as exported; after cleaning, 99% of the 1,131 records are, and the other 17 items are on a checklist.
  The pipeline removed 26 duplicates and 5 junk rows, made 1,741 fixes, and matched 346 spellings of customer names to 298 real customers.

## What the buyer gets

| Output | What it is |
| --- | --- |
| [`report/index.html`](report/index.html) | The monthly report as a web page: key numbers, the before/after data-quality summary, charts (each with a "Show as table" view), who owes what, and what to check. No JavaScript, so it opens straight from disk. |
| [`report/tidewell-report-2026-11.xlsx`](report/tidewell-report-2026-11.xlsx) | The same report in Excel: a Summary sheet with native charts, Data quality, Unpaid invoices, an Issues to check sheet with a "Done?" column, and the clean Jobs, Invoices, Payments and Customers tables, all filterable. |
| [`output/`](output/) | The tidy tables as CSV: `jobs`, `invoices`, `payments`, `customers`, `jobs_with_invoices` (one row per job with its invoice and payment) and `issues_log` (every fix and flag). |

Next month, the office drops the new exports into `data/raw/` and runs the same command.

## How it is tested

```bash
.venv/bin/python -m pytest
```

- **Unit tests** ([`tests/test_rules.py`](tests/test_rules.py), [`tests/test_customers.py`](tests/test_customers.py)) cover each cleaning rule on the kinds of values the exports really contain, including the cases that must not match.
- **End-to-end tests** ([`tests/test_pipeline.py`](tests/test_pipeline.py)) generate fresh exports, run the whole pipeline, and compare the result with the generator's ground truth: every job appears exactly once with the right date, type and status; customers are matched with no false merges and no splits; every invoice is linked to the right job; monthly revenue matches to the cent; the unpaid list, the held invoice and the never-invoiced jobs are exactly the planted ones.
- **Report tests** ([`tests/test_report.py`](tests/test_report.py), [`tests/test_outputs.py`](tests/test_outputs.py)) check that weeks, job types and ageing add up to the headline numbers, and that the committed report and tables are what `clean.py` produces today.
- **Edge-case tests** ([`tests/test_edge_cases.py`](tests/test_edge_cases.py)) feed in what the committed data does not contain, such as unreadable dates and a month with no jobs, and check that the pipeline flags them and both reports still build.

## Tools

Python 3.11+, [pandas](https://pandas.pydata.org/) for the tables, [openpyxl](https://openpyxl.readthedocs.io/) to read the spreadsheet and write the Excel report, and [pytest](https://pytest.org/) and [Ruff](https://docs.astral.sh/ruff/) for tests and linting.
The fuzzy name matching uses Python's standard `difflib`, and the web report's charts are inline SVG and HTML, so there is no charting library or JavaScript bundle.

## Reproduce it

From this folder:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt   # or requirements.txt to run without tests

.venv/bin/python generate_data.py   # optional: rebuilds data/raw/ (same files for the same seed)
.venv/bin/python clean.py           # cleans the data and writes output/ and report/
.venv/bin/python -m pytest          # runs the tests
.venv/bin/ruff check .              # lints the code
```

`clean.py --month 2026-10` builds the report for another month.
To view the web report as it appears on GitHub Pages, serve the repository root (`python3 -m http.server 8000`) and open <http://localhost:8000/data-samples/data-cleaning-automation/report/>.

## Assumptions and limits

- VAT is the Irish 13.5% rate for repair and maintenance work, on every invoice.
- The euro-sterling rates in `config.py` are illustrative round figures, not official ECB rates.
- A blank town is filled from the same customer's other records, or else from the main town of the Eircode routing area (A91 is Dundalk), which can be a nearby village in reality.
- A sterling invoice with no readable date cannot be converted to euro, so it is left out of the euro totals, shown in pounds beside the unpaid total, and listed for the office to check.
- Payments are matched to invoices one to one; part payments and one payment covering several invoices would need another rule.

## Files

```text
data-cleaning-automation/
├── clean.py              the one command: clean the exports and build the report
├── generate_data.py      rebuilds the synthetic exports in data/raw/
├── tidewell/             the pipeline: config, rules, load, jobs, customers, invoices, payments,
│                         quality (issue log), metrics, report_html, report_excel, synthetic
├── data/raw/             the four messy exports (synthetic, seed 2026)
├── output/               the tidy tables and the issue log, as CSV
├── report/               the monthly report: index.html, the Excel workbook and the page's assets
├── tests/                unit, end-to-end and report tests
├── gallery/              compose.html and render.sh for the Fiverr gallery image
├── requirements.txt      runtime dependencies
└── requirements-dev.txt  plus pytest and Ruff
```

## Fiverr gallery image

[`../../fiverr-gallery/data/data-cleaning-automation.png`](../../fiverr-gallery/data/data-cleaning-automation.png) is a 1280x769 image for the "analyze your data and build clear dashboards" gig: rows 1-21 of the real messy spreadsheet on the left, with the cells that needed fixing highlighted, and the generated report on the right.
It has no contact details, URLs or prices.
To rebuild it after changing the report, run `python clean.py` and then `gallery/render.sh` (it needs Node.js for [chrome-devtools-axi](https://www.npmjs.com/package/chrome-devtools-axi)).

## Credits

The report uses the [Inter](https://github.com/rsms/inter) and [Plus Jakarta Sans](https://github.com/tokotype/PlusJakartaSans) typefaces under the SIL Open Font License 1.1; the license texts ship next to the font files in [`report/assets/fonts/`](report/assets/fonts/).
The gallery caption uses [Manrope](https://github.com/googlefonts/manrope) from the portfolio hub.
