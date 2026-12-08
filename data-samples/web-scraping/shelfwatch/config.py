"""Settings in one place: where to scrape, how politely, and where files go."""

from __future__ import annotations

from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_DIR / "output"
SNAPSHOT_DIR = PROJECT_DIR / "snapshots"
# Where a trial run (--limit or --max-pages) writes unless --out is given, so it never touches output/.
TRIAL_OUTPUT_DIR = PROJECT_DIR / "output-trial"

# Books to Scrape is a sandbox built for scraping practice ("We love being scraped!").
# Its prices and ratings are random and have no real meaning.
SITE_NAME = "Books to Scrape (scraping sandbox)"
BASE_URL = "https://books.toscrape.com/"
START_URL = "https://books.toscrape.com/catalogue/page-1.html"

# A generic, honest bot name: no personal name or email.
USER_AGENT = "PortfolioDemoBot/1.0 (portfolio web scraping demo)"

# Seconds between requests. One request at a time, never faster than MIN_DELAY.
DEFAULT_DELAY = 1.0
MIN_DELAY = 0.5
TIMEOUT = 20
# Retries for timeouts, connection errors, 429 and 5xx responses, with exponential backoff.
MAX_RETRIES = 3
BACKOFF_BASE = 2.0
# Never wait longer than this for a Retry-After header; give up on the page instead.
MAX_RETRY_AFTER = 120
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})

# The sandbox files some books under two catch-all categories rather than a real genre.
# They stay in the data as scraped, but the category insights leave them out and count them.
PLACEHOLDER_CATEGORIES = frozenset({"Default", "Add a comment"})

# A product with this many copies or fewer is flagged "Low stock".
LOW_STOCK = 3
# Prices are compared to the penny.
PRICE_TOLERANCE = 0.005

# Column order of products.csv and of every snapshot.
PRODUCT_COLUMNS = [
    "upc",
    "title",
    "category",
    "price_gbp",
    "in_stock",
    "stock_count",
    "rating",
    "reviews",
    "url",
    "scraped_at",
]
