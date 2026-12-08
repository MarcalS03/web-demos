# Fernlight Studio - personal brand demo

A design-led website for **Fernlight Studio**, a fictional wedding, family and brand photographer based on the Cooley Peninsula in Co. Louth, Ireland.
It is one of three demo sites in this repo that show what a small business can get from a freelance web developer.

**Live demo:** https://marcals03.github.io/web-demos/personal-brand/

> Fernlight Studio, Saorla Keane, her clients and their reviews are all made up.
> The phone number (+353 42 000 0000) and email (hello@example.com) are placeholders, and the forms do not send anything.

![Home page on desktop](screenshots/01-desktop-home.png)

## The brief

A personal brand site for a creative professional who sells on trust and taste, not on price.
It had to feel warm and editorial, put the photographs first, and make it easy for a couple, a family or a small business owner to check a date.

## What is on the site

| Page | What it shows |
| --- | --- |
| [Home](index.html) | Hero photo collage, filterable portfolio gallery with a full-screen viewer, three priced packages, how booking works, client reviews and the latest journal posts. |
| [About](about.html) | Saorla's story, working principles, a typical wedding-day timeline and an FAQ. |
| [Journal](journal/) | A simple blog with a featured post and three full articles. |
| [Contact](contact.html) | An enquiry form with friendly validation, a confirmation screen and the studio details. |

### Features

- **Portfolio gallery** with Weddings, Families and Brand & portrait filters and a keyboard-friendly photo viewer (arrow keys, Escape and large touch-friendly buttons).
- **Enquiry form** that checks each field, explains what to fix in plain language, moves focus to the first problem and shows a summary when it passes.
  Arriving from a package button (for example `contact.html?type=wedding`) pre-selects the session type.
- **Responsive layout** that works from 360px phones up to wide desktops, with a full-screen mobile menu.
- **Accessible by design:** semantic landmarks, a skip link, labelled controls, visible focus styles, `aria-invalid` with linked error messages, an announced error summary, and a reduced-motion mode.
- **Search-ready:** unique titles and meta descriptions, Open Graph tags, and JSON-LD structured data (`ProfessionalService`, `Person`, `ContactPage`, `Blog` and `BlogPosting`).
- **Fast:** self-hosted subset fonts, responsive WebP images with `srcset`, lazy loading below the fold and no frameworks.
  Lighthouse mobile scores are 94 to 100 for Performance and 100 for Accessibility, Best Practices and SEO on every page.

## Screenshots

| Desktop (1280 x 769) | |
| --- | --- |
| ![Home hero](screenshots/01-desktop-home.png) | ![Portfolio gallery](screenshots/02-desktop-gallery.png) |
| ![Packages](screenshots/03-desktop-packages.png) | ![Enquiry form](screenshots/04-desktop-contact.png) |

| Mobile (390px wide) | |
| --- | --- |
| ![Home on mobile](screenshots/05-mobile-home.png) | ![Portfolio gallery on mobile](screenshots/06-mobile-gallery.png) |

## How it is built

Plain HTML, CSS and a small amount of vanilla JavaScript.
There is no build step, no framework and no tracking, and every path is relative so the folder works anywhere.

```
personal-brand/
├── index.html, about.html, contact.html
├── journal/                 blog index and three posts
├── assets/css/style.css     design tokens, layout and components
├── assets/js/main.js        menu, gallery filters, photo viewer, form validation
├── assets/fonts/            Fraunces and Manrope (WOFF2, Latin subset)
├── assets/img/              optimised WebP photos, favicon and social image
└── screenshots/             gallery images for the portfolio listing
```

All content is readable without JavaScript.
The script only adds the mobile menu toggle, the gallery filters and viewer, and client-side form checks.

## Preview locally

From the repository root:

```sh
python3 -m http.server 8000
```

Then open http://localhost:8000/personal-brand/ in a browser.

## Credits

### Photos

All photos are from [Unsplash](https://unsplash.com) and used under the [Unsplash License](https://unsplash.com/license).
They were resized, cropped and converted to WebP for the web.
The people, names, captions and places attached to them on this site are fictional and are not the real subjects or locations.

| File | Photo | Photographer |
| --- | --- | --- |
| `wedding-quiraing` (also the hero and Open Graph image) | Couple embracing on a green hillside below jagged peaks | [Micah & Sammie Chaffin](https://unsplash.com/photos/ipT_602ZLS8) |
| `wedding-hill-walk` | Bride and groom walking hand in hand up a grassy hill | [Micah & Sammie Chaffin](https://unsplash.com/photos/i9QDRIryMHs) |
| `wedding-fog` | Couple embracing on a foggy mountainside | [Micah & Sammie Chaffin](https://unsplash.com/photos/5m2w8ZXgRwc) |
| `wedding-beach-sunset` | Newlyweds walking into the sea at sunset | [Fotógrafo Samuel Cruz](https://unsplash.com/photos/ejUtbAi71_s) |
| `wedding-shoreline` | Bride and groom kissing at the water's edge | [Jen Theodore](https://unsplash.com/photos/uIHchSu0h88) |
| `wedding-bouquet` | Black and white detail of a bride's hands holding her bouquet | [Irene Bersani](https://unsplash.com/photos/gj7snb1RKac) |
| `wedding-lake` | Groom with his arm around the bride, looking out over a lake | [Irina Iriser](https://unsplash.com/photos/E1SEbZF1oZQ) |
| `family-boardwalk` | Family walking down a wooden boardwalk through tall grass | [Jessica Rockowitz](https://unsplash.com/photos/_U_M_S-G5zE) |
| `family-field` (also a review avatar) | Parents with two young sons on a wooden fence at golden hour | [Mushvig Niftaliyev](https://unsplash.com/photos/Hh4Boy-k5rg) |
| `family-shore` | Silhouette of a parent and toddler walking through the shallows | [Tim Mossholder](https://unsplash.com/photos/4VkGIl-2z18) |
| `family-newborn` | Mother holding her newborn by a bright window | [Olivia Anne Snyder](https://unsplash.com/photos/NkNpDBdi6A0) |
| `family-mum-baby` | Mother touching noses with her baby | [Ana Tablas](https://unsplash.com/photos/oB0xbLwcaMw) |
| `brand-potter` (also a review avatar) | Potter checking a cup in her studio | [Vitaly Gariev](https://unsplash.com/photos/xkHs2KdUGwo) |
| `brand-florist` | Florist at work in her plant-filled shop | [Ellicia](https://unsplash.com/photos/24HcJhf0u6M) |
| `brand-baker` | Baker in a denim apron holding a fresh sourdough loaf | [Alfonso Betancourt](https://unsplash.com/photos/giPbBoGISgM) |
| `portrait-older-man` | Black and white portrait of an older man smiling | [Graham Smith](https://unsplash.com/photos/WI0pVpdzsZk) |
| `landscape-heather` | Heather-covered hillside above a mountain lake | [K. Mitch Hodge](https://unsplash.com/photos/lIRLJWMU_jU) |
| `landscape-valley` | Green mountains sloping down to a reservoir | [K. Mitch Hodge](https://unsplash.com/photos/P_QW-s3568c) |
| `saorla` (Saorla portrait and avatar) | Saorla Keane holding her camera | [Lia Den](https://unsplash.com/photos/M9i4yJ6VMPo) |

### Fonts

- [Fraunces](https://github.com/undercasetype/Fraunces) by Undercase Type, SIL Open Font License 1.1.
- [Manrope](https://github.com/sharanda/manrope) by Mikhail Sharanda, SIL Open Font License 1.1.

Both are self-hosted from the Google Fonts Latin subsets.
