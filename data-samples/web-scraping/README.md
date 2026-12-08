# Web scraping: a competitor price and stock monitor in Python

A small online shop wants to know what a competitor charges and what they have in stock, every week, without someone copying a catalogue by hand.
This sample is a polite Python scraper that collects a whole 1,000-product catalogue into a clean CSV and a formatted Excel workbook, then compares it with the last run and flags every price and stock change.

**The target is [Books to Scrape](https://books.toscrape.com/), a sandbox shop built for scraping practice, standing in for a competitor's site.**
Its prices, stock levels and ratings are random and have no real meaning.
The "last week" run that the tracker compares against is **simulated**, because the sandbox never changes (see [The tracker and the simulated baseline](#the-tracker-and-the-simulated-baseline)).

**Summary page:** [`index.html`](index.html).
**Workbook:** [`output/competitor-prices-2026-12-08.xlsx`](output/competitor-prices-2026-12-08.xlsx).
**Data:** [`output/products.csv`](output/products.csv) and [`output/changes.csv`](output/changes.csv).

![Fiverr gallery image: a product page's HTML on the left, the generated workbook's Changes sheet on the right](../../fiverr-gallery/data/web-scraping.png)

## The business question

A shop owner selling the same kind of stock as a competitor wants a weekly answer to:

1. What does the competitor sell, in which categories, and at what prices?
2. What changed since last week: which prices went up or down, what sold out, what came back, what is new?
3. What is about to run out (three copies or fewer)?

Done by hand, that means opening 1,050 pages and typing into a spreadsheet, and doing it again next week.

## Why this target, and how the scraper stays polite

Scraping is only done here on a site that invites it.
Books to Scrape is a public practice site built by Zyte: its banner calls it "a demo website for web scraping purposes" and says "We love being scraped!", and it has no robots.txt (it returns HTTP 404, so nothing is disallowed).
Two other practice sites were considered and set aside.
The Web Scraper test shop's robots.txt disallows exactly the product and pagination pages a scraper needs, and Scrape This Site holds country statistics and sports results, with no prices or stock to track.

The scraper behaves the same way it would on a client's target:

- **robots.txt first.** It reads robots.txt before any page and checks every URL against it; if robots.txt cannot be reached at all, it stops without fetching anything. A `Crawl-delay` there is honoured.
- **One request at a time**, at least one second apart, with a clear, generic User-Agent: `PortfolioDemoBot/1.0 (portfolio web scraping demo)`.
- **Retries with backoff** for timeouts, connection errors, HTTP 429 and 5xx, honouring `Retry-After`, and giving up on a page rather than waiting more than two minutes.
- **No half-finished runs.** If a page still fails after its retries, a full run stops without saving a snapshot or touching the outputs, and names the failed pages; re-running with the same `--cache` asks only for those. Pages robots.txt forbids are listed in `issues.csv` instead and do not stop the run.
- **No personal data.** Only product facts are collected: title, category, price, stock, rating, number of reviews, product code and link.
- **A page cache** (`--cache`) saves each page once, so an interrupted crawl resumes without asking the site for the same page twice.

## The approach

`python scrape.py` runs four steps (the code is in [`shelfwatch/`](shelfwatch/)):

1. **Fetch** ([`fetch.py`](shelfwatch/fetch.py)): every request goes through one `Fetcher` that applies the rules above.
2. **Crawl and parse** ([`crawl.py`](shelfwatch/crawl.py), [`parse.py`](shelfwatch/parse.py)): walk the 50 catalogue pages by their "next" links (a repeated page ends the walk, so it can never loop), collect the product links, visit each product page once, and turn it into typed values.
   The price becomes a number, "In stock (22 available)" becomes `in_stock = yes` and `stock_count = 22`, the star rating class "Three" becomes 3, and the category comes from the breadcrumb.
   A missing or unreadable field is left blank and listed in `issues.csv`, never guessed; duplicates are dropped by product code (UPC).
3. **Compare** ([`compare.py`](shelfwatch/compare.py)): each complete run is saved as a dated snapshot in [`snapshots/`](snapshots/) and compared with the newest older one, matched on UPC.
   A run with failed pages is never saved, so a page that could not be fetched never shows up as a removed listing.
   A change is one of: price up, price down, sold out, back in stock, fewer in stock, more in stock, new listing or removed listing.
4. **Report** ([`summary.py`](shelfwatch/summary.py), [`report_excel.py`](shelfwatch/report_excel.py), [`report_html.py`](shelfwatch/report_html.py)): the CSVs, the Excel workbook and the summary page, all from the same numbers.

A sample of the clean data (`output/products.csv`):

| upc | title | category | price_gbp | in_stock | stock_count | rating | reviews |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| a897fe39b1053632 | A Light in the Attic | Poetry | 51.77 | yes | 22 | 3 | 0 |
| 90fa61229261140a | Tipping the Velvet | Historical Fiction | 53.74 | yes | 20 | 1 | 0 |

Each row also has the product link and the time it was scraped.

## Results

The crawl on 8 December 2026 collected **all 1,000 products from 50 categories**, with no failed pages, no missing fields and no duplicates.

- **Prices:** half the catalogue costs between £22.11 and £47.46 (median £35.98, full range £10.00 to £59.99), spread almost evenly across the £10 bands.
- **Categories:** Nonfiction is the biggest real category (110 products). Among categories with ten or more products, Travel is dearest on average (£39.79) and Food and Drink cheapest (£31.41).
- **A data-quality catch:** 219 products (22%) sit in two catch-all categories, "Default" and "Add a comment", instead of a real genre.
  They are kept exactly as scraped, counted in the reports, and left out of the category comparisons so they do not pose as the "biggest category".
- **Stock:** 8,585 copies in stock, and 308 products are down to three copies or fewer.
- **Ratings do not predict price** (one-star books average £34.56, five-star £35.37), as expected on a sandbox that assigns both at random.

Against the simulated previous week, the tracker reports **37 changes**: 18 price changes (11 up, 7 down), 15 stock changes (3 back in stock, 9 with fewer copies, 3 with more) and 4 new listings.

The first live crawl was interrupted twice on the development machine (it ran out of memory, for reasons unrelated to the scraper).
Because every page was cached as it arrived, each restart fetched only what was still missing, and no page was requested twice.
The committed [`run_log.json`](output/run_log.json) is the final, resumed pass: 6 requests sent and 1,045 pages read from the cache.

## The tracker and the simulated baseline

A scheduled tracker is only interesting when something changes, and Books to Scrape never does: two real runs a week apart would be identical.
So [`make_baseline.py`](make_baseline.py) builds a "previous week" snapshot from the real one and plants a known, seeded set of differences ([`shelfwatch/simulate.py`](shelfwatch/simulate.py)): 11 prices set lower last week (so they show as rises), 7 set higher, 3 products out of stock, 12 different stock counts, and 4 products removed so they show up as new.
The file is named [`snapshots/2026-12-01-simulated.csv`](snapshots/2026-12-01-simulated.csv), and the workbook and summary page both say the comparison is simulated.
The current run is always real.
A test checks that the tracker finds exactly the planted changes and nothing else.

On a real target the same command would run on a schedule (cron, Windows Task Scheduler or a GitHub Actions schedule), and each week's snapshot would be compared with the one before.

## What the buyer gets

| Output | What it is |
| --- | --- |
| [`output/competitor-prices-2026-12-08.xlsx`](output/competitor-prices-2026-12-08.xlsx) | The workbook: a Summary sheet with headline numbers, the biggest change of each kind and two native charts; every product, filterable and frozen at the header; every change with colour-coded flags; a Categories table; and a Run log saying how the data was collected. |
| [`output/products.csv`](output/products.csv) | The clean catalogue, one row per product, ready for any tool. |
| [`output/changes.csv`](output/changes.csv) | Every change since the last run, with old and new values and the % change. |
| [`output/issues.csv`](output/issues.csv) | Anything the scraper could not use: failed pages, missing fields, odd values, duplicates. Empty for this run. |
| [`index.html`](index.html) | A one-page summary of the same results, for a quick look in a browser. |

## How it is tested

The tests never touch the network: the parsers run against pages saved from the sandbox in [`tests/fixtures/`](tests/fixtures/), and the fetcher and crawl run against a fake session with a fake clock.

```bash
.venv/bin/python -m pytest
```

- **Parsing** ([`test_parse.py`](tests/test_parse.py)): real catalogue and product pages, plus edited copies with fields removed or garbled, which must come back blank and reported, not guessed.
- **Politeness** ([`test_fetch.py`](tests/test_fetch.py)): robots.txt rules, the delay between requests, retries and backoff, `Retry-After`, no retry on a 404, the cache, and the page decoding that keeps "£" from turning into "Â£".
- **Crawl** ([`test_crawl.py`](tests/test_crawl.py)): pagination, a loop in the "next" links, duplicate links and products, failed and forbidden pages, and missing fields over a small fake shop.
- **Tracker** ([`test_compare.py`](tests/test_compare.py)): every kind of change, the penny tolerance, and the simulated baseline producing exactly its planted changes.
- **Outputs** ([`test_outputs.py`](tests/test_outputs.py), [`test_edge_cases.py`](tests/test_edge_cases.py)): the committed files are complete, add up, and are exactly what the code produces; a first run, an unchanged run, an empty run, a run with a failed page, a trial run and an unreachable robots.txt all behave sensibly.

## Tools

Python 3.11+, [requests](https://requests.readthedocs.io/) to fetch pages, [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/) to parse them, [pandas](https://pandas.pydata.org/) for the tables and the comparison, [openpyxl](https://openpyxl.readthedocs.io/) for the Excel workbook, and [pytest](https://pytest.org/) and [Ruff](https://docs.astral.sh/ruff/) for tests and linting.
robots.txt is read with Python's standard `urllib.robotparser`, and the summary page's charts are inline SVG, so there is no charting library or JavaScript.

## Reproduce it

From this folder:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt   # or requirements.txt to run without tests

.venv/bin/python scrape.py --limit 40         # a quick trial: 40 products into output-trial/
.venv/bin/python scrape.py --cache cache       # the full crawl: about 1,050 pages, an hour or more
.venv/bin/python make_baseline.py              # optional: rebuild the simulated previous week
.venv/bin/python scrape.py --rebuild           # rebuild every output from the snapshots, no network
.venv/bin/python -m pytest                     # run the tests
.venv/bin/ruff check .                         # lint the code
```

A full crawl saves today's snapshot and compares it with the newest older one; `--compare-with FILE` picks another.
If any page fails, the full crawl writes nothing and lists the failed pages; run the same command again and the cache means only those are fetched.
A trial run (`--limit` or `--max-pages`) saves no snapshot, never rewrites `index.html`, and writes to `output-trial/` (ignored by git) unless `--out` is given.
To view the summary page as it appears on GitHub Pages, serve the repository root (`python3 -m http.server 8000`) and open <http://localhost:8000/data-samples/web-scraping/>.

## Assumptions and limits

- The parsers are written for this site's HTML; another site needs its own `parse.py`, while the fetcher, crawl, tracker and reports carry over.
- Products are matched across runs by UPC, so a product whose code changes would show as one removed and one new listing.
- Stock counts are what the product page says ("22 available"); the scraper does not try to buy anything to test them.
- The site is small and static, so a plain requests crawl is enough; a site that builds its pages with JavaScript would need a headless browser.

## Files

```text
web-scraping/
├── scrape.py             the one command: crawl, compare and build every output
├── make_baseline.py      builds the simulated previous-week snapshot
├── shelfwatch/           config, fetch, parse, crawl, store, compare, simulate, summary,
│                         report_excel, report_html
├── snapshots/            one CSV per run: the real 2026-12-08 crawl and the simulated 2026-12-01 week
├── output/               products, changes, issues, run log and the Excel workbook
├── index.html            the summary page
├── assets/               the page's fonts and favicon
├── tests/                parser, fetcher, crawl, tracker and output tests, with saved fixture pages
├── gallery/              compose.html and render.sh for the Fiverr gallery image
├── requirements.txt      runtime dependencies
└── requirements-dev.txt  plus pytest and Ruff
```

## Fiverr gallery image

[`../../fiverr-gallery/data/web-scraping.png`](../../fiverr-gallery/data/web-scraping.png) is a 1280x769 image for the "I will scrape websites and deliver clean data in Excel or CSV" gig: a real product page's HTML on the left, with the scraped values highlighted, and the generated workbook's Changes sheet on the right.
It shows percentages rather than prices, and has no contact details or URLs.
To rebuild it after a new run, run `gallery/render.sh` (it needs Node.js for [chrome-devtools-axi](https://www.npmjs.com/package/chrome-devtools-axi)).

## Credits

The summary page and gallery image use the [Inter](https://github.com/rsms/inter) and [Manrope](https://github.com/googlefonts/manrope) typefaces under the SIL Open Font License 1.1; the license texts ship next to the font files in [`assets/fonts/`](assets/fonts/).
The practice catalogue is [Books to Scrape](https://books.toscrape.com/), a public sandbox for learning web scraping.
