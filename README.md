# Soteras Digital

Soteras Digital builds websites and data reports for small businesses.
It is the freelance web development and data analysis business of Marcal Soteras, based in Ireland and working remotely.
This repository is its website, with every demo site and data sample it links to.
Everything is plain static HTML, CSS and a little vanilla JavaScript, hosted for free on GitHub Pages, plus one small Cloudflare Worker that emails the free-mockup form's answers.
The one exception is `wordpress/`, a WordPress theme whose finished page is saved here as static files.

**Live site:** https://soterasdigital.com/

![The Soteras Digital site at 1280x769](hub/screenshots/desktop-1280x769.png)

## What the site offers

| Service | Packages, starting prices in euro |
| --- | --- |
| Websites | One-page site from €150, up to 5 pages from €250, up to 8 pages from €350, all with hosting set-up. |
| Data analysis | Clean-up and summary from €45, dashboard and insights from €120, full analysis and automation from €240. |

Every price is a starting price for a typical job, with a fixed quote agreed before any work begins.

The page has a hero, Services, Work (a carousel of websites, then one of data projects, each with its client's testimonial when there is one), How I work, About and a closing "Get a free homepage mockup" band.
Every "Get a free mockup" button opens the booking form at `/book/` in a new tab, like every other link that leaves the homepage.
The site's metadata includes Open Graph tags and JSON-LD (`ProfessionalService`, founded by Marcal Soteras, serving Ireland and remote clients).

## What's inside

| Path | What it is |
| --- | --- |
| `index.html` | The Soteras Digital site: hero, services and prices, work, how I work, about and the free-mockup band. |
| `book/` | The free homepage mockup forms: a choice between a quick form (one screen) and a detailed form (six steps, with photos), a "Book by email" alternative and a way back to the homepage. |
| `privacy.html` | Privacy notice: what details are held from mockup bookings, enquiries and one-off outreach emails, why, and how to object. Linked from the site footer and the form. |
| `robots.txt`, `sitemap.xml` | Crawler rules and the list of public pages for search engines. Add a new public page to `sitemap.xml`; leave out pages marked `noindex`. |
| `favicon.ico` | The bracket favicon for browsers and crawlers that request `/favicon.ico` directly. |
| `hub/` | Assets used only by the site: styles (`css/`), scripts (`js/`), fonts, images and screenshots. |
| `hub/js/content.js` | All swappable site content in one place: contact links, the form's endpoint, the Google Ads settings and the website and data projects with their testimonials. |
| `hub/js/quick.js` | The short mockup form on the four service pages: checks and sends it, shows the thank-you, passes the ad's tags on to `/book/` links and runs the phone bar. Three of the service pages add a line under the button that links to the detailed form. |
| `hub/js/ads.js` | Google Ads conversion counting: the Reject / Accept cookie bar, consent mode and the conversion calls, all off while `ads.id` in `content.js` is empty. |
| `hub/js/booking.js` | The free-mockup questions and the brief they become, shared by the form, the "Book by email" links and the Worker. |
| `worker/` | The Cloudflare Worker that emails the form's answers as a brief (see [`worker/README.md`](worker/README.md)). |
| `hub/img/` | Logo (`logo.svg`), the bracket favicon (`favicon.svg`, with `favicon-32.png` and `apple-touch-icon.png` fallbacks), the 1200x630 share image (`og-image.png`) and the card thumbnails. |
| `preview/relief-barbershop/` | Unlisted redesign mockup of a real barber's website, with a browser-only referral demo (get a link and QR code, the friend's landing page, a till page, two sample emails). Marked `noindex`, left out of `sitemap.xml` and not linked from the homepage; it carries its own fonts, photos and a vendored MIT QR library (`js/qrcode.js`). Remove the folder once the shop decides. |
| `websites-for-trades/`, `websites-for-salons-and-barbers/`, `websites-for-cafes-and-restaurants/`, `fix-my-website/` | Four lean service landing pages a business searching Google can land on. Each shows the matching demo, the from-€150 price, how the work goes, a short FAQ and a short free-mockup form in the hero (see below), with its own title, description and JSON-LD, and is listed in `sitemap.xml` and linked from the homepage's Websites card. Their prices are the homepage's website prices; change them together (see Updating the site). |
| `preview/samples/` | Stock photos for mockups when a business has none of its own: 9 trades, 4 photos each at 480 and 960 px, `sample.css` for the visible "Sample photo" tag and a README crediting every photo and licence. |
| `restaurant/` | Demo website for a made-up restaurant / café. |
| `trades/` | Demo website for a made-up trades / service business. |
| `wordpress/` | The trades demo rebuilt as a WordPress block theme, with a saved copy of the finished page, editor screenshots and a presentation page. Marked `noindex`, left out of `sitemap.xml` and not linked from the homepage (see [`wordpress/README.md`](wordpress/README.md)). |
| `personal-brand/` | Demo website for a made-up personal brand. |
| `data-samples/` | Data analysis samples, one folder each with its own README. |
| `data-samples/excel-sales-dashboard/` | Messy café till exports cleaned in Python and turned into an Excel dashboard, with a web preview (synthetic data). |
| `data-samples/data-cleaning-automation/` | A Python pipeline that cleans four messy exports for the made-up Tidewell plumber and builds a monthly Excel and web report (synthetic data). |
| `data-samples/public-data-dashboard/` | An interactive dashboard of Irish retail sales on real CSO data. |
| `data-samples/web-scraping/` | A polite Python scraper that collects a 1,000-product practice catalogue into Excel and flags price and stock changes. |
| `data-samples/spreadsheet-automation/` | A job tracker for the made-up Tidewell plumber: Excel formulas plus a Google Sheets Apps Script menu (synthetic data). |
| `fiverr-gallery/` | Fiverr gig gallery images: the three website gig images with the page and script that render them, and the data gig images in `data/`. |
| `.github/workflows/pages.yml` | Deploys the repository root to GitHub Pages on every push to `main`. |
| `.github/workflows/checks.yml` | Validates the HTML, checks links and runs the Worker's tests on every pull request (see [Checks](#checks)). |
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

- `contact` holds the Upwork and email links used across the site.
  Every one of those links also carries a static copy of its address in the HTML (`index.html`, `book/index.html`, `privacy.html` and the four service pages' no-JavaScript notes), shown without JavaScript and kept if a value here is empty; keep them in sync when an address changes.
- `booking.endpoint` is where the free-mockup form sends its answers.
  It points at the booking Worker ([`worker/README.md`](worker/README.md)); left empty, the form instead opens the visitor's email app with their answers filled in.
  Email links are capped at about 1,900 characters, so when answers are too long the free-text ones are shortened in that email, each marked for the visitor to add the rest; if that is still not enough, the longest optional ones are left out whole and named on one line. The business name, town, name, email and referral are never cut.
- `ads` holds the Google Ads tag `id`, the `conversion` and `emailConversion` labels and the `value` (euro) recorded per mockup request, which overrides the value in Google Ads. Leave `id` empty and the site has no cookie bar, no Google tag and no "Cookie settings" link (see the Google Ads paragraph above).
- `websites` holds the Websites carousel, one entry per project in display order: category, name, tagline, link and thumbnail.
  `kind` is `'client'` for a client's live site (its link reads "Visit the site") or `'demo'` for a demo site (labelled "Demo site").
  Put a real client project first; the comment at the top of `content.js` has a block to copy.
- `data` holds the Data analysis carousel: name, summary, data source note, live link, case study link and thumbnail.
- Any project can carry a `testimonial` (`quote`, `name`, `role`), shown under that project and moving with it through the carousel.
  Without one, nothing shows under the project.
  A project shows a drawn "Screenshot coming soon" placeholder while its thumbnail is empty, and no link while its `href` is empty.

The four service pages put a short form beside the hero copy (under it on phones) instead of a button that opens `/book/`: business name, town or area, website or Facebook page (optional), name and email.
On `fix-my-website/` it is a "free website check" and the website address is required.
It posts to the same Worker as `/book/` as a "short request" (`kind` `short` or `check`), so the same trap field and 5-second check apply.
A visitor who presses Send sooner is made to wait the few seconds rather than dropped.
The brief is headed "Short request" and looks the business up before the mockup ("Before the mockup"): its website, Facebook page and Google listing (found by name and town when there is no link), asking by email first only if what it does is unclear.
On the trades, salons and cafés pages, one line under the button links to the detailed form (`/book/?form=detailed`, in a new tab); the website check on `fix-my-website/` has none.
After sending a mockup request, the card becomes a thank-you with an "Add more detail" button to the same detailed form; the website check's thank-you keeps its link to `/book/`.
The header and closing-band buttons jump to the form, and on phones a slim "Get a free mockup" bar is pinned to the bottom while the form is out of view and the cookie bar is not showing.
The round photo by the form title is `hub/img/marcal.webp`.

A request sent from a page opened from an ad (`?src=ads-a`) carries `src` and `landing` as hidden answers, so the short brief has the same `Ad campaign:` line as the full one. The thank-you link to `/book/` carries them too, because `hub/js/hub.js` only rewrites links that exist when the page loads.

### The two forms on `/book/`

`/book/` opens on a choice between two forms, each card listing its advantages and disadvantages: the quick form (about 1 minute) and the detailed form (about 15 minutes).
`/book/?form=quick` and `/book/?form=detailed` skip the choice; `ref`, `src` and `landing` keep working beside them.
Both forms share one set of answers in the page, so switching between them keeps what was typed (nothing is stored in the browser between visits).

- **Quick form:** the five short questions on one screen, sent as a `short` request, exactly like the service pages' form (so it gets the lookup-first brief and the checklist with the quote).
- **Detailed form:** six steps: Your business, What the site needs, About you, Your sections, The look, and Timing and contact.
  The 7 required questions are unchanged; the 15 new ones are optional.
  Step 4 shows a content box only for each section picked in step 2 (services, menu and menu photo, gallery, reviews, booking link, opening hours and map address), and is skipped when no picked section needs one.
  About you, a main photo, common questions and the phone and email to show are asked of everyone, and a logo upload appears under "Do you have a logo or brand colours?" when the answer has a logo.
  The "What photos do you have?" question is gone, because the uploads replace it; the "Menu" section is now "Food or drinks menu", and "Questions and answers" is replaced by the always-asked common questions box.
- **Photos:** the form shrinks each one in the browser to at most 1,600 px on its long side and about a ninth of 10 MB, and sends them as files beside the answers: at most 1 main photo, 6 gallery photos, 1 logo and 1 menu photo.
  The Worker accepts only JPEG or PNG by content, 1.5 MB each and 10 MB in all, and attaches them to the brief email as `main-photo.jpg`, `gallery-1.jpg`, `logo.png` and so on.
  If sending fails, the fallback opens the visitor's email app with their answers and the thank-you asks them to attach their photos (a link cannot carry files).
- **The brief:** a detailed request arrives as a "Mockup brief" with About, Sections, Show on the site, Photos, a "Still missing" list (each picked section left blank) and "Before the mockup": build from their answers and photos, look up only what is still missing.
  "Book by email" carries the content lines and asks the visitor to attach their photos and logo; the link stays under 1,900 characters.
- The time on the cards is an estimate. A realistic fill, timed in real time, is described in the pull request that added these forms.

The form's questions live in `hub/js/booking.js`, shared with the Worker; see [`worker/README.md`](worker/README.md) for when a change there needs a Worker redeploy.

A card or link can prefill the optional referral question: `/book/?ref=CODE` fills it with the code exactly as written (trimmed, 120 characters at most), and the visitor can edit or clear it. The site keeps no list of referrers, so a new referrer only needs a new card. The code appears as `Referred by: CODE` under the received line of the brief and as ` (referred by CODE)` at the end of the email subject.

Google Ads are tracked with a campaign code, plus conversion counting that needs the visitor's consent (see the end of this paragraph). Each ad links to its landing page with `?src=ads-a`, `ads-b` or `ads-c`. On a page opened that way, `hub/js/hub.js` adds `src` and `landing` (the first page landed on) to its links to `/book/` and to the site's other pages, and puts an `Ad campaign:` line in the "Book by email" draft; nothing is stored. `/book/` reads both from the link and sends them as hidden answers (`HIDDEN` in `hub/js/booking.js`), which the form never shows and the Worker drops unless they are well formed. The brief carries them as `Ad campaign: ads-a (landed on /fix-my-website/)` under the received line, separate from the visible referral question and its `?ref=` code. Redeploy the Worker after changing them. Conversion counting is off until `ads.id` in `hub/js/content.js` is set (`value` is the euro value recorded for each "Mockup request" and is changed there, not in Google Ads, because it is sent with every conversion; `conversion` and `emailConversion` are the labels of the "Mockup request" and optional "Email enquiry" Google Ads actions). Then `hub/js/ads.js` shows a Reject / Accept bar on the homepage, the four service pages and `/book/`, and loads Google's gtag.js only after Accept, with consent mode v2 defaults denied (Accept grants `ad_storage` and `ad_user_data`; `ad_personalization` stays denied; no Google Analytics). `quick.js` and `book.js` call `SOTERAS_ADS.conversion()` once per confirmed send, never for the bot trap or a failed send, and an email-link click counts as the email enquiry. The choice is kept in localStorage under `soteras-ads-consent`, and the footer's "Cookie settings" button reopens the bar. The privacy notice's "Google Ads measurement" section describes it.

Service prices appear in several places, so change them all together: the Services section, the JSON-LD block, the meta description, the hero trust list and the hero panel in `index.html`, each service page's title, meta and share-tag descriptions, JSON-LD, hero trust list, price heading and tiers (and the cost answer on `fix-my-website/`), the package-size answers in `hub/js/booking.js`, the share image `hub/img/og-image.png`, and the price table at the top of this README.

Thumbnails go in `hub/img/` as 960x600 WebP images (16:10) made from the top of each demo's home page or each sample's own page.

## Mockups

A mockup is built after a business says yes, from what the business already shows in public: its website, its Facebook page and its Google listing.
Nothing is asked before the mockup unless what the business does is unclear. Everything else is asked once, on a short checklist, after they like it.
Anything not found is left out, never invented.

- **Where they are built.** Every mockup of a real business is built and published on a private, unguessable Cloudflare link outside this repository, so it can be deleted for good. It carries that business's looked-up address, phone, hours and prices, and this repository is public and keeps its history, which would break the privacy notice's promise to delete within 12 months. `preview/` is for made-up demos only. `preview/relief-barbershop/` is the exception: it is a real shop's mockup with its own photos, published here before this rule.
- **Hidden from search.** Every mockup page has `<meta name="robots" content="noindex, nofollow">` and stays out of `sitemap.xml` and the homepage's links.
- **Footer.** Each mockup footer says "Mockup by Soteras Digital".
- **Photos.** A business's own photos, copied from its own site or Facebook posts, carry no tag. Where it has none, use a photo from `preview/samples/`, wrapped in `.sample` so the tag "Sample photo" shows on it, and add the line "Photos marked Sample are stand-ins until you send your own." to the footer.

## Custom domain

The site is served at https://soterasdigital.com/, set as the custom domain in the repository's GitHub Pages settings; the old GitHub Pages address redirects there.
Every link inside the site is relative, while the canonical links, Open Graph tags and JSON-LD in each page's `<head>` use absolute https://soterasdigital.com/ addresses.

## Deployment

The `Deploy to GitHub Pages` workflow publishes the repository root whenever `main` changes.
It needs a one-time setting in the repository: **Settings > Pages > Build and deployment > Source = GitHub Actions**.

## Checks

The `Site checks` workflow runs on every pull request and every push to `main`, and fails if any check finds a problem:

- **HTML validation** runs [html-validate](https://html-validate.org/) on every `.html` file against the HTML standard, plus whole-page checks such as heading order.
  Its settings are in `.htmlvalidate.mjs`, and `.htmlvalidateignore` lists the files it skips.
- **Meta and share tags** runs `scripts/check-meta.mjs` over every `.html` file Git tracks and fails a page whose `<head>` lacks a `meta name="description"` with text, or any of `og:title`, `og:description`, `og:image`, `og:url` and `og:type`, or whose `og:image` is not an absolute `https://soterasdigital.com/` address.
  Add a new page's tags when you add the page.
  A page that nobody opens as a page (saved fragments, gallery render pages, test data, the pipeline's regenerated report) goes in `EXEMPT` at the top of that script with a reason; a mockup that is never shared can be listed there too.
  `npm run test:meta` runs the checker's own tests.
- **Internal links** runs [lychee](https://lychee.cli.rs/) offline over every `.html` file, so every link, image, script and `#fragment` that points inside the site must resolve to a real file and id.
  Its settings are in `lychee.toml`.
- **Booking Worker tests** run the tests in `worker/test/` with Node's built-in test runner: the question list, the brief, and the Worker's checks and email.

Both skip the saved third-party pages in `data-samples/web-scraping/tests/fixtures/`, which are test data rather than pages of this site.
External links are checked weekly (Mondays) and on demand from the Actions tab, never on a pull request, so a slow or bot-blocking outside site cannot fail one.

To run the same checks locally from the repository root, with Node.js 22.22 or 24.8 or later and [lychee](https://lychee.cli.rs/guides/getting-started/) installed:

```bash
npm ci                     # installs html-validate, the only dependency
npm run check:html         # HTML validation
npm run check:meta         # meta descriptions and Open Graph tags
lychee --offline --config lychee.toml './**/*.html'   # internal links
lychee --config lychee.toml './**/*.html'             # internal and external links
(cd worker && npm test)    # the booking Worker's tests
```

## Before handing a site over

Before a site or mockup goes to a client, run `npm run check:meta` and confirm it passes: every page has a meta description and Open Graph tags (title, description, image, URL, type), so a shared link shows a proper preview.
Soteras writes these as part of building the pages; the client only supplies the business's own wording.

## Screenshots

Current site screenshots live in `hub/screenshots/`:

- `desktop-1280x769.png` and `desktop-full-page.png`
- `mobile-390x844.png` and `mobile-full-page.png`
- `service-page-1280x800.png` and `service-page-390x844.png`: a service page with its short form

## Credits

The demo businesses are fictional.
The site uses the [Inter](https://github.com/rsms/inter) and [Manrope](https://github.com/googlefonts/manrope) typefaces, self-hosted under the SIL Open Font License (see `hub/fonts/`).
The mockup in `preview/relief-barbershop/` also self-hosts Outfit and Playfair Display (SIL Open Font License, see `preview/relief-barbershop/fonts/`) and the MIT-licensed qrcode-generator.
