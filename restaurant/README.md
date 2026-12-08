# Saltmarsh Café & Kitchen - restaurant demo site

A one-page website for **Saltmarsh Café & Kitchen**, a fictional all-day café and bistro near the quays in Dundalk, Co. Louth.
It is a portfolio demo that shows what a small food business can get: a menu, opening hours, a map, a booking form and a photo gallery, all fast and mobile-friendly.

> Saltmarsh is not a real business.
> The address (12 Marsh Row), phone number (042 000 0000) and email (saltmarsh@example.com) are placeholders, and the booking form does not send anything.

**Live demo:** <https://marcals03.github.io/web-demos/restaurant/>

![Desktop hero of the Saltmarsh site](screenshots/01-hero-desktop.png)

## The business

Saltmarsh is named after the salt marshes that line Dundalk Bay.
It serves breakfast and lunch seven days a week and a short supper menu from Thursday to Saturday, with a weekly three-course Supper Club.
The copy leans on real local produce (Carlingford oysters, Cooley lamb, fish landed at Clogherhead) to give the site a believable Louth feel without copying any real restaurant.

## Features

- **Hero with clear calls to action:** "Book a table" and "See the menu", plus a live "Open now / Opens at / Closed now" status worked out from the opening hours.
- **Tabbed menu:** Breakfast, Lunch, Supper and Coffee & bakes, built on the WAI-ARIA tabs pattern with arrow-key support. The tab that fits the time of day opens first. Without JavaScript, all four menus are simply listed.
- **Dietary tags and an allergen note,** as Irish food businesses are expected to provide.
- **Photo gallery with a lightbox:** uses the native `<dialog>` element, with keyboard navigation, captions and focus returned to the photo you opened.
- **Opening hours** with today's row highlighted, and a **static map** of Dundalk with a "Get directions" link to OpenStreetMap.
  The map is a pre-rendered image instead of an embedded iframe, so it costs one small WebP rather than a heavy third-party script.
- **Booking form** with friendly inline validation: required fields, email and phone format, dates within the next 60 days, Sunday hours, supper times only on Thursday to Saturday, and no times that have already passed today.
  A successful "booking" shows a personalised confirmation and a clear demo-site note.
- **Click-to-call and booking bar** pinned to the bottom of the screen on phones.
- **SEO basics:** a descriptive title and meta description, a canonical URL, Open Graph and Twitter card tags with a 1200x630 preview image, a sensible heading outline, and `Restaurant` JSON-LD structured data (fictional address, opening hours, cuisine, price range).

## Tech

- Plain HTML, CSS and a small vanilla JavaScript file.
  No framework, no build step and no dependencies.
- All paths are relative, so the site works from any folder, including GitHub Pages at `/web-demos/restaurant/`.
- Fonts are self-hosted WOFF2 files (Fraunces and Figtree, latin subset) with `font-display: swap` and preloading.
- Photos are stored locally as compressed WebP at display sizes, with `srcset`, explicit dimensions (no layout shift) and lazy loading below the fold.
- Responsive from 360px phones up to wide desktops, with a mobile-first stylesheet.
- Accessibility: semantic landmarks, a skip link, labelled form fields with error messages linked through `aria-describedby`, visible keyboard focus, `prefers-reduced-motion` support and colour contrast that meets WCAG AA.

### Lighthouse

Measured locally with Lighthouse 13 in its default mobile mode (simulated slow 4G):

| Performance | Accessibility | Best practices | SEO |
| --- | --- | --- | --- |
| 96 | 100 | 100 | 100 |

The desktop run scores 100 in all four categories.

## Run it locally

From the repository root:

```sh
python3 -m http.server 8000
```

Then open <http://localhost:8000/restaurant/>.

## Files

```text
restaurant/
├── index.html        the whole page
├── css/styles.css    design tokens, layout and components
├── js/main.js        mobile menu, menu tabs, open-now status, lightbox, booking form
├── fonts/            self-hosted WOFF2 fonts
├── img/              optimised photos, the map and the social preview image
├── screenshots/      gallery images for Fiverr and Upwork listings
└── favicon.svg
```

## Screenshots

Desktop shots are 1280x769, the size Fiverr recommends for gig gallery images.
Mobile shots are 390px wide at 2x pixel density.

| File | Shows |
| --- | --- |
| `01-hero-desktop.png` | Hero, navigation and open-now status |
| `02-menu-desktop.png` | Tabbed menu |
| `03-gallery-desktop.png` | Photo gallery |
| `04-hours-map-desktop.png` | Opening hours, contact details and map |
| `05-booking-desktop.png` | Booking form, filled in |
| `06-mobile-hero.png` | Mobile hero with the call and book bar |
| `07-mobile-menu.png` | Mobile menu tabs |
| `08-mobile-showcase.png` | Both mobile views in phone frames, sized 1280x769 |

## Credits

### Photos

All photos are from [Unsplash](https://unsplash.com/) and used under the [Unsplash License](https://unsplash.com/license).
They were resized and compressed for the web.

| Image | Photographer | Source |
| --- | --- | --- |
| `interior-window` | [Nacho Carretero Molero](https://unsplash.com/@carreteromolero) | [Unsplash](https://unsplash.com/photos/IsgFynW-woY) |
| `avocado-toast` | [Andrew Spencer](https://unsplash.com/@iam_aspencer) | [Unsplash](https://unsplash.com/photos/P7oGUDHswIA) |
| `barista` | [Joey Zhou](https://unsplash.com/@joeyzzz) | [Unsplash](https://unsplash.com/photos/c0nwj_lC9jk) |
| `flat-white` | [tabitha turner](https://unsplash.com/@tabithaturnervisuals) | [Unsplash](https://unsplash.com/photos/3n3mPoGko8g) |
| `seafood-chowder` | [Helgi Olgeirsson](https://unsplash.com/@keepsake_media) | [Unsplash](https://unsplash.com/photos/bRhFobbyOsA) |
| `oysters` | [Mitili Mitili](https://unsplash.com/@mitiliemitili) | [Unsplash](https://unsplash.com/photos/TnZnJO4DSdQ) |
| `full-irish` | [Jonathan Farber](https://unsplash.com/@farber) | [Unsplash](https://unsplash.com/photos/W3cKs5KeT2c) |
| `fish-and-chips` | [Nick Fewings](https://unsplash.com/@jannerboy62) | [Unsplash](https://unsplash.com/photos/hfK401V_NXk) |
| `coast-walk` | [Joseph Kelly](https://unsplash.com/@joseph90rcg) | [Unsplash](https://unsplash.com/photos/EXM15s1wDwM) |
| `dining-room` | [Chesley McCarty](https://unsplash.com/@thetangledtomato) | [Unsplash](https://unsplash.com/photos/ZimlF1xeZ8k) |
| `candlelit-supper` | [Yosuke Ota](https://unsplash.com/@yosuke_ota) | [Unsplash](https://unsplash.com/photos/5Hmmadtt-tc) |

### Map

The map image is built from OpenStreetMap tiles, toned down to match the site's palette.
Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the Open Database License.
The pin marks the fictional café, not a real business.

### Fonts

[Fraunces](https://fonts.google.com/specimen/Fraunces) by Undercase Type and [Figtree](https://fonts.google.com/specimen/Figtree) by Erik Kennedy, both under the [SIL Open Font License 1.1](https://openfontlicense.org/).
