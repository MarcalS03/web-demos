# Soteras Digital

Soteras Digital builds websites and data reports for small businesses.
It is the freelance web development and data analysis business of Marcal Soteras, based in Ireland and working remotely.
This repository is its website, with every demo site and data sample it links to.
Everything is plain static HTML, CSS and a little vanilla JavaScript, hosted for free on GitHub Pages.

**Live site:** https://soterasdigital.com/

![The Soteras Digital site at 1280x769](hub/screenshots/desktop-1280x769.png)

## What the site offers

| Service | Packages, starting prices in euro |
| --- | --- |
| Websites | One-page site from €150, up to 5 pages from €250, up to 8 pages from €350, all with hosting set-up. |
| Data analysis | Clean-up and summary from €45, dashboard and insights from €120, full analysis and automation from €240. |

Every price is a starting price for a typical job, with a fixed quote agreed before any work begins.
The same packages are sold as Fiverr gigs.

The page has a hero, Services, Work (the demo websites and data samples), How I work, About and Contact.
The site's metadata includes Open Graph tags and JSON-LD (`ProfessionalService`, founded by Marcal Soteras, serving Ireland and remote clients).

## What's inside

| Path | What it is |
| --- | --- |
| `index.html` | The Soteras Digital site: hero, services and prices, work, how I work, about and contact. |
| `privacy.html` | Privacy notice: what details are held for one-off outreach emails, where they came from and how to object. Linked from the site footer. |
| `robots.txt`, `sitemap.xml` | Crawler rules and the list of public pages for search engines. Add a new public page to `sitemap.xml`; leave out pages marked `noindex`. |
| `favicon.ico` | The bracket favicon for browsers and crawlers that request `/favicon.ico` directly. |
| `hub/` | Assets used only by the site: styles (`css/`), scripts (`js/`), fonts, images and screenshots. |
| `hub/js/content.js` | All swappable site content in one place: contact links, demo site cards and data samples. |
| `hub/img/` | Logo (`logo.svg`), the bracket favicon (`favicon.svg`, with `favicon-32.png` and `apple-touch-icon.png` fallbacks), the 1200x630 share image (`og-image.png`) and the card thumbnails. |
| `restaurant/` | Demo website for a made-up restaurant / café. |
| `trades/` | Demo website for a made-up trades / service business. |
| `personal-brand/` | Demo website for a made-up personal brand. |
| `data-samples/` | Data analysis samples, one folder each with its own README. |
| `data-samples/excel-sales-dashboard/` | Messy café till exports cleaned in Python and turned into an Excel dashboard, with a web preview (synthetic data). |
| `data-samples/data-cleaning-automation/` | A Python pipeline that cleans four messy exports for the made-up Tidewell plumber and builds a monthly Excel and web report (synthetic data). |
| `data-samples/public-data-dashboard/` | An interactive dashboard of Irish retail sales on real CSO data. |
| `data-samples/web-scraping/` | A polite Python scraper that collects a 1,000-product practice catalogue into Excel and flags price and stock changes. |
| `data-samples/spreadsheet-automation/` | A job tracker for the made-up Tidewell plumber: Excel formulas plus a Google Sheets Apps Script menu (synthetic data). |
| `fiverr-gallery/` | Fiverr gig gallery images: the three website gig images with the page and script that render them, and the data gig images in `data/`. |
| `.github/workflows/pages.yml` | Deploys the repository root to GitHub Pages on every push to `main`. |
| `.github/workflows/checks.yml` | Validates the HTML and checks links on every pull request (see [Checks](#checks)). |
| `package.json`, `.htmlvalidate.mjs`, `.htmlvalidateignore`, `lychee.toml` | Settings for those checks. The site itself has no build step. |

Each demo site and data sample lives in its own folder with its own `index.html`, so it is served at `https://soterasdigital.com/<folder>/`.

## Preview locally

No build step is needed.
From the repository root, start any static file server and open the printed address:

```bash
python3 -m http.server 8000
# then open http://localhost:8000/
```

Use a server rather than opening `index.html` directly, so relative links between the site and the demos behave exactly as they do on GitHub Pages.

## Updating the site

Open `hub/js/content.js` and edit the data there:

- `contact` holds the Fiverr, Upwork and email links used across the page.
  `email` is the one place for the work email, used by the contact section and the privacy notice (`privacy.html` also repeats it in its static markup so it shows without JavaScript).
  The service-card "Order on Fiverr" and "Ask a question" buttons in `index.html` also carry static copies of the Fiverr link and the email; keep all of these in sync when they change.
  An empty value makes the contact section's buttons point to the contact section, while the service-card buttons keep their static links (an empty email also makes the email button read "Email me").
- `demos` holds one entry per demo site: name, tagline, folder link and thumbnail.
  A card shows a "coming soon" style while its name, tagline or thumbnail is empty.
- `samples` holds one entry per data analysis sample: name, summary, data source note, live link, case study link and thumbnail.
  A card shows a drawn placeholder while its thumbnail is empty.

The demo and sample counts in the hero panel follow the number of entries in `demos` and `samples`.
Service prices appear in several places, so change them all together: the Services section, the JSON-LD block, the meta description, the hero trust list and the hero panel in `index.html`, the share image `hub/img/og-image.png`, and the price table at the top of this README.

Thumbnails go in `hub/img/` as 960x600 WebP images (16:10) made from the top of each demo's home page or each sample's own page.

## Custom domain

The site is served at https://soterasdigital.com/, set as the custom domain in the repository's GitHub Pages settings; the old GitHub Pages address redirects there.
Every link inside the site is relative, while the canonical links, Open Graph tags and JSON-LD in each page's `<head>` use absolute https://soterasdigital.com/ addresses.

## Deployment

The `Deploy to GitHub Pages` workflow publishes the repository root whenever `main` changes.
It needs a one-time setting in the repository: **Settings > Pages > Build and deployment > Source = GitHub Actions**.

## Checks

The `Site checks` workflow runs on every pull request and every push to `main`, and fails if either check finds a problem:

- **HTML validation** runs [html-validate](https://html-validate.org/) on every `.html` file against the HTML standard, plus whole-page checks such as heading order.
  Its settings are in `.htmlvalidate.mjs`, and `.htmlvalidateignore` lists the files it skips.
- **Internal links** runs [lychee](https://lychee.cli.rs/) offline over every `.html` file, so every link, image, script and `#fragment` that points inside the site must resolve to a real file and id.
  Its settings are in `lychee.toml`.

Both skip the saved third-party pages in `data-samples/web-scraping/tests/fixtures/`, which are test data rather than pages of this site.
External links are checked weekly (Mondays) and on demand from the Actions tab, never on a pull request, so a slow or bot-blocking outside site cannot fail one.

To run the same checks locally from the repository root, with Node.js 22.22 or 24.8 or later and [lychee](https://lychee.cli.rs/guides/getting-started/) installed:

```bash
npm ci                     # installs html-validate, the only dependency
npm run check:html         # HTML validation
lychee --offline --config lychee.toml './**/*.html'   # internal links
lychee --config lychee.toml './**/*.html'             # internal and external links
```

## Screenshots

Current site screenshots live in `hub/screenshots/`:

- `desktop-1280x769.png` and `desktop-full-page.png`
- `mobile-390x844.png` and `mobile-full-page.png`

## Credits

The demo businesses are fictional.
The site uses the [Inter](https://github.com/rsms/inter) and [Manrope](https://github.com/googlefonts/manrope) typefaces, self-hosted under the SIL Open Font License (see `hub/fonts/`).
