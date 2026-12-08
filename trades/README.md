# Tidewell Plumbing & Heating (demo site)

A one-page website for a plumbing and heating business in Dundalk, Co. Louth.
It shows what a small trades or service business gets from a freelance web build: clear prices, a quote form, reviews, a service-area map and one-tap calling on phones.

**Tidewell Plumbing & Heating is fictional.**
The name, address, phone number (042 555 0199), email (tidewell@example.com), reviews and statistics are all made up for this demo.
The site says so in the footer, the reviews section and the form confirmation.

Live demo: <https://marcals03.github.io/web-demos/trades/>

![Desktop hero](screenshots/01-desktop-hero.png)

## What's on the page

| Section | What it shows |
| --- | --- |
| Top bar and sticky header | Opening hours, 24/7 emergency line, and a click-to-call button that stays visible while scrolling |
| Hero | Headline, free-quote and call buttons, rating badge and response-time chip |
| Services & prices | Six services with "from" prices including VAT, with the emergency service highlighted |
| How it works | Three steps from first call to finished job, plus key numbers |
| Recent work | Four recent jobs with photos and the town they were in |
| Reviews | Average rating and six sample reviews |
| Service area | Hand-drawn SVG map of Co. Louth with same-day and next-day zones |
| FAQ | Six common questions, built with native `<details>` so they work without JavaScript |
| Quote form | Validated in the browser, with friendly error messages and a confirmation screen; nothing is sent |
| Mobile call bar | Fixed "Call now" and "Free quote" buttons on phones |

## How it's built

- Plain HTML, CSS and a little vanilla JavaScript, with no framework and no build step.
- All paths are relative, so the site works from any folder, including `/web-demos/trades/` on GitHub Pages.
- Responsive from 360px phones up to wide desktops, mobile-first with breakpoints at 640px, 768px and 1024px.
- Fonts are self-hosted WOFF2 files, preloaded so headings never flash in a fallback font.
- Photos are resized WebP files (14-52 KB each) with explicit sizes, lazy loading below the fold and a `srcset` for the hero.
- Icons are an inline SVG sprite, so they need no extra requests.

### Accessibility

- Semantic landmarks, one `h1`, ordered headings and a skip link.
- Every form field has a visible label; errors are announced through `aria-describedby` and `aria-invalid`, and focus moves to the first problem.
- Visible keyboard focus styles everywhere, and colour contrast meets WCAG AA.
- Smooth scrolling and transitions switch off for visitors who prefer reduced motion.

### SEO basics

- Descriptive `<title>`, meta description and canonical URL.
- Open Graph and Twitter card tags with a 1200×630 share image (`img/og-image.jpg`).
- JSON-LD structured data of type [`Plumber`](https://schema.org/Plumber) (a `LocalBusiness` subtype) with address, opening hours, area served and a price list.

### Lighthouse (mobile, local server)

| Performance | Accessibility | Best practices | SEO |
| --- | --- | --- | --- |
| 99 | 100 | 100 | 100 |

## Preview locally

From the repository root:

```bash
python3 -m http.server 8000
```

Then open <http://localhost:8000/trades/>.

## Screenshots

Ready-made gallery images live in [`screenshots/`](screenshots/).
Desktop shots are 1280×769, the size Fiverr uses for gig images, and mobile shots are 390×844 at 2x.

1. `01-desktop-hero.png`
2. `02-desktop-services-prices.png`
3. `03-desktop-reviews.png`
4. `04-desktop-service-area.png`
5. `05-desktop-quote-form.png`
6. `06-mobile-hero.png`
7. `07-mobile-services-prices.png`

## Files

```text
trades/
├── index.html          the whole page, including JSON-LD
├── css/styles.css      all styles
├── js/main.js          mobile menu and quote form
├── fonts/              self-hosted Inter and Plus Jakarta Sans (latin subset)
├── img/                optimised WebP photos and the share image
├── favicon.svg
└── screenshots/        gallery images
```

## Credits

### Photos

All photos come from [Pexels](https://www.pexels.com/) and are used under the [Pexels License](https://www.pexels.com/license/), which allows free use without attribution.
They are credited here anyway.
Each was resized and converted to WebP, and its embedded metadata was removed.

| File | Photo | Photographer |
| --- | --- | --- |
| `hero-boiler-service-*.webp`, `og-image.jpg` | [Technician Maintaining Heating System in Workshop](https://www.pexels.com/photo/34938442/) | [МОБО Модульные Котельные](https://www.pexels.com/@2157750954/) |
| `job-walk-in-shower.webp` | [Modern bathroom interior with shower enclosure](https://www.pexels.com/photo/7018388/) | [Max Vakhtbovych](https://www.pexels.com/@artbovich/) |
| `job-boiler-repair.webp` | [Plumber Repairing Power Source](https://www.pexels.com/photo/7859953/) | [Heiko Ruth](https://www.pexels.com/@heiko-ruth-53441229/) |
| `job-radiator-valve.webp` | [Hand of a Person Turning the Radiator Valve](https://www.pexels.com/photo/12644994/) | [BOOM 💥 Photography](https://www.pexels.com/@boom/) |
| `job-pipework.webp` | [Plumber Installs Pipe Fittings](https://www.pexels.com/photo/6419128/) | [Anıl Karakaya](https://www.pexels.com/@anilkarakaya/) |

### Fonts

[Inter](https://github.com/rsms/inter) and [Plus Jakarta Sans](https://github.com/tokotype/PlusJakartaSans) are used under the [SIL Open Font License 1.1](https://openfontlicense.org/).
Their copyright notices and the full license text ship next to the font files in [`fonts/OFL-Inter.txt`](fonts/OFL-Inter.txt) and [`fonts/OFL-PlusJakartaSans.txt`](fonts/OFL-PlusJakartaSans.txt).

### Map

The service-area map is an illustrative SVG drawn for this site from approximate town coordinates.
It is not to scale.
