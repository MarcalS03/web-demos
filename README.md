# web-demos

Demo websites and data analysis samples for my freelance web development and data analysis work.
Everything is plain static HTML, CSS and a little vanilla JavaScript, hosted for free on GitHub Pages.

**Live portfolio:** https://marcals03.github.io/web-demos/

The landing page is a single hub that links every demo, so one URL can go on Fiverr, Upwork, a CV or LinkedIn.

## What's inside

| Path | What it is |
| --- | --- |
| `index.html` | The portfolio hub: intro, web demos, data analysis samples, packages and contact. |
| `hub/` | Assets used only by the hub: styles (`css/`), scripts (`js/`), fonts, images and screenshots. |
| `hub/js/content.js` | All swappable hub content in one place: contact links, demo site cards and data samples. |
| `restaurant/` | Demo website for a made-up restaurant / café. |
| `trades/` | Demo website for a made-up trades / service business. |
| `personal-brand/` | Demo website for a made-up personal brand. |
| `data-samples/` | Data analysis samples, one folder each with its own README (`public-data-dashboard/`: Irish retail dashboard on CSO data). |
| `data-samples/data-cleaning-automation/` | Data sample: a Python pipeline that cleans four messy exports for the made-up Tidewell plumber and builds a monthly Excel and web report (synthetic data). Its Fiverr gallery image is `fiverr-gallery/data/data-cleaning-automation.png`. |
| `data-samples/excel-sales-dashboard/` | Data analysis sample: messy café till exports cleaned in Python and turned into an Excel dashboard, with a web preview. |
| `data-samples/web-scraping/` | Web scraping sample: a polite Python scraper turns a 1,000-product practice shop into a clean CSV and Excel workbook, and flags price and stock changes since the last run. Its Fiverr gallery image is `fiverr-gallery/data/web-scraping.png`. |
| `fiverr-gallery/` | Fiverr gig gallery images: the three website gig images with the page and script that render them, and the data gig images in `data/`. |
| `.github/workflows/pages.yml` | Deploys the repository root to GitHub Pages on every push to `main`. |

Each demo site lives in its own folder with its own `index.html`, so it is served at `https://marcals03.github.io/web-demos/<folder>/`.

## Preview locally

No build step is needed.
From the repository root, start any static file server and open the printed address:

```bash
python3 -m http.server 8000
# then open http://localhost:8000/
```

Use a server rather than opening `index.html` directly, so relative links between the hub and the demo sites behave exactly as they do on GitHub Pages.

## Updating the hub

Open `hub/js/content.js` and edit the data there:

- `contact` holds the Fiverr, Upwork and email links used across the page.
  A value stays empty until a real one exists, and its buttons then point to the contact section (an empty email also makes the email button read "Email me").
- `demos` holds one entry per demo site: name, tagline, folder link and thumbnail.
  A card shows a "coming soon" style while its name, tagline or thumbnail is empty.
- `samples` holds one entry per data analysis sample: name, summary, data source note, tools, live link, case study link and thumbnail.
  A card shows a drawn placeholder while its thumbnail is empty.

Thumbnails go in `hub/img/` as 960x600 WebP images (16:10) made from the top of each demo's home page or each sample's own screenshot.

## Deployment

The `Deploy to GitHub Pages` workflow publishes the repository root whenever `main` changes.
It needs a one-time setting in the repository: **Settings > Pages > Build and deployment > Source = GitHub Actions**.

## Screenshots

Current hub screenshots live in `hub/screenshots/`:

- `desktop-1280x769.png` and `desktop-full-page.png`
- `mobile-390x844.png` and `mobile-full-page.png`

## Credits

The demo businesses are fictional.
The hub uses the [Inter](https://github.com/rsms/inter) and [Manrope](https://github.com/googlefonts/manrope) typefaces, self-hosted under the SIL Open Font License (see `hub/fonts/`).
