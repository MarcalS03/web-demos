# Tidewell as a WordPress block theme

A WordPress sample: the [Tidewell demo](../trades/) (a fictional plumber in Dundalk) rebuilt as a block theme, with every section of the page.
It exists so a WordPress client can be shown a real WordPress build, next to the hand-coded demos.

**Live:** https://soterasdigital.com/wordpress/ (the page, screenshots of it and of WordPress's editor).
The page is unlisted: it is marked `noindex`, left out of `sitemap.xml` and not linked from the homepage, because its content repeats `/trades/`.

## What's inside

| Path | What it is |
| --- | --- |
| `index.html`, `css/page.css` | The presentation page: screenshots of the built page and the editor, and links to both. |
| `demo/` | The finished page as static files, saved from the running WordPress site (see [Refresh the static page](#refresh-the-static-page)). GitHub Pages cannot run WordPress, so this is what visitors open. |
| `screenshots/` | The pictures on the presentation page: six of the built page and two of the Site Editor. |
| `tidewell-block-theme/` | The theme. Copy this folder into a WordPress site's `wp-content/themes/` and activate it. |
| `tools/export-static.py` | Saves the running site as the `demo/` folder. |

## The theme

| File | What it holds |
| --- | --- |
| `theme.json` | Colour palette, the Inter and Plus Jakarta Sans fonts, font sizes, layout width and the default button and heading looks. This is what the editor's Styles panel changes. |
| `style.css` | The theme header, and the styles `theme.json` cannot express: grids, cards, the sticky header, the call bar and the icons. |
| `templates/front-page.html` | The homepage: top bar, header, the eight section patterns, footer. `index.html` is the fallback for any other page. |
| `parts/` | Top bar, header (logo, Navigation block, call button) and footer, including the phone call bar. |
| `patterns/` | One pattern per section: hero, services, steps, recent work, reviews, area, FAQ and quote. A client can insert any of them on a new page. |
| `functions.php` | Loads the stylesheet and the quote-form script, and registers the pattern category. |
| `assets/` | The self-hosted fonts, the photos and `quote-form.js`. |

Everything a client would change is a core block: headings, paragraphs, lists, buttons, images, quotes and the Details block for the FAQ.
Two parts are raw HTML blocks: the service-area map (an SVG drawn for the demo) and the quote form.

### Things to know

- **Never name a palette colour `text`.** WordPress turns a palette slug into the class `has-<slug>-color`, and a colour called `text` produces `has-text-color`, which WordPress already uses for every block that has a custom text colour.
  The clash turns text dark wherever that class appears. The body-copy colour is called `body` here for that reason; avoid `background` and `link` too.
- **Patterns, not a template full of blocks.** The homepage template points at patterns, and the Site Editor expands them into editable blocks.
  The patterns are PHP files so image addresses follow the theme's location.
- **Icons are CSS masks** built from the demo's SVG icons, so they take the text colour and need no icon plugin.
- **The quote form sends nothing**, like the static demo's. On a client site it would be replaced by a forms plugin's block.
- **Editor styles load from `style.css`** (`add_editor_style`), so the editor canvas looks like the front end.

## Run it locally

Nothing has to be installed.
This is how the sample was built, in a throwaway folder:

1. Unzip a portable PHP 8.4 for Windows (with the `pdo_sqlite`, `sqlite3`, `mbstring`, `openssl`, `curl`, `fileinfo`, `gd`, `zip` and `intl` extensions switched on in `php.ini`), WordPress, the [SQLite Database Integration](https://wordpress.org/plugins/sqlite-database-integration/) plugin and `wp-cli.phar`.
2. Copy the plugin's `db.copy` to `wp-content/db.php` and fill in its two placeholders, then add a `wp-config.php` with empty database settings.
3. `php wp-cli.phar core install ...`, copy `tidewell-block-theme/` into `wp-content/themes/`, and run `theme activate tidewell-block-theme`.
4. `php -S 127.0.0.1:8791 -t <wordpress folder>` and open the printed address. Log in at `/wp-admin/`, then open Appearance, Editor.

SQLite keeps the whole site in one file, so no database server is needed.
Delete the folder when finished.

## Refresh the static page

With the site running at `http://localhost:8791`, from the repository root:

```bash
python -I wordpress/tools/export-static.py http://localhost:8791 wordpress/demo
```

The script fetches the front page logged out, makes every address relative and copies the stylesheets, scripts, fonts and photos the page names.
Re-run it after any change to the theme, then commit `demo/`.

## Credits

The photos, fonts and map are the Tidewell demo's; see the credits in [`../trades/README.md`](../trades/README.md).
The fonts ship with their SIL Open Font License texts in `tidewell-block-theme/assets/fonts/`.
