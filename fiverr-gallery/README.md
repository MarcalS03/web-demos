# Fiverr gig gallery images

Three gallery images for the Fiverr gig "I will build a modern responsive website for your small business".
Each one shows a demo site's desktop view in a browser frame next to its phone view, with a short caption.

| Image | Demo site | Caption |
| --- | --- | --- |
| `01-restaurant.png` | Saltmarsh Café & Kitchen (`restaurant/`) | Restaurant website |
| `02-trades.png` | Tidewell Plumbing & Heating (`trades/`) | Trades website |
| `03-personal-brand.png` | Fernlight Studio (`personal-brand/`) | Photographer website |

All three are 1280x769 PNGs, Fiverr's gig image size.
Upload them in this order: Fiverr uses the first gallery image as the search thumbnail, so the restaurant image comes first.

![Restaurant gallery image](01-restaurant.png)

## Design

- One layout for the whole set: caption across the top, a browser frame on the left and a phone frame on the right.
- Captions use the hub's Manrope font, so the set reads as one seller's work.
- Background, accent and phone colours come from each demo site's own CSS tokens.
- The caption stays readable at thumbnail size (about 300px wide).

Fiverr does not allow contact details, URLs, prices or other platforms' logos in gallery images.
The browser address bar is left blank, and no image shows a phone number, email, price or "best" style claim.

## Files

| Path | What it is |
| --- | --- |
| `compose.html` | The composition page. `compose.html?site=restaurant` (or `trades`, `personal-brand`) draws one image at 1280x769. Captions and colours are in the `SITES` object at the bottom. |
| `render.sh` | Serves the repository locally, opens each composition in headless Chrome and saves the three PNGs. |
| `shots/` | The source screenshots the compositions use, one desktop (1280x769) and one phone (390x844 at 2x) per site. |
| `data/` | Gallery images for the data analysis gig. Each one is rendered by its sample's own tools, for example `data-samples/public-data-dashboard/tools/render.sh`. |

### Where the source screenshots come from

- `restaurant-desktop.png` and `restaurant-mobile.png` are copies of `restaurant/screenshots/01-hero-desktop.png` and `06-mobile-hero.png`.
- `trades-mobile.png` is a copy of `trades/screenshots/06-mobile-hero.png`.
- `personal-brand-desktop.png` is a copy of `personal-brand/screenshots/01-desktop-home.png`.
- `trades-desktop.png` is a fresh capture of the trades hero in which the two phone-number buttons read "Call us".
  The label is changed in the browser for the capture only, the trades site keeps its number.
- `personal-brand-mobile.png` is a fresh capture of the personal brand home page at a full 390x844 phone screen, so it fills the phone frame.
  It is scrolled to the hero photo so the screen ends on whitespace below the hero buttons instead of cutting through one.

## Regenerating

You need python3 and Node.js.
`render.sh` runs [chrome-devtools-axi](https://www.npmjs.com/package/chrome-devtools-axi) through `npx`, so nothing is installed into the repository.

```bash
# Re-render the three images from shots/ (after editing compose.html, for example)
fiverr-gallery/render.sh

# Also re-capture the two fresh screenshots from the demo sites first
fiverr-gallery/render.sh --recapture
```

`--recapture` needs the `trades/` and `personal-brand/` sites in the repository.
If chrome-devtools-axi cannot find Chrome, set `CHROME_DEVTOOLS_AXI_EXECUTABLE_PATH` to a Chrome binary.
The script checks that every image comes out at exactly the expected size.

To use a different screenshot, replace the file in `shots/` (keep the name and size) and run `render.sh`.
