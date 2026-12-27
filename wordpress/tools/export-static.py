"""Saves the running local WordPress front page as a static folder that GitHub Pages can serve.

Usage (from the repository root):
    python -I wordpress/tools/export-static.py http://localhost:8791 wordpress/demo

The page is fetched logged out, so no admin bar or session data is saved. Every address on the
local site becomes relative, and each theme, core stylesheet and script the page names is copied
next to it. Nothing is rewritten by hand afterwards: re-run this after changing the theme.
"""
import pathlib
import re
import shutil
import sys
import urllib.request

base = sys.argv[1].rstrip('/')
out = pathlib.Path(sys.argv[2])


def get(url):
    with urllib.request.urlopen(url) as r:
        return r.read()


html = get(base + '/').decode('utf-8')
html = html.replace('\\/', '/')
html = html.replace(base + '/', '')
html = html.replace(base, './')

# Links that only make sense on a live WordPress: feeds, the REST API and editor discovery.
html = re.sub(r"<link rel=['\"](?:alternate|https://api\.w\.org/|EditURI|wlwmanifest|shortlink|canonical)['\"][^>]*>\s*", '', html)
html = re.sub(r"<link rel='dns-prefetch'[^>]*>\s*", '', html)
html = re.sub(r"\?ver=[0-9A-Za-z.\-]+", '', html)

# An import map needs ./ in front of a relative address; without it the browser reads a bare specifier.
html = re.sub(r'(<script id="wp-importmap"[^>]*>.*?</script>)', lambda m: m.group(1).replace('":"wp-', '":"./wp-'), html, flags=re.S)

assets = sorted(set(re.findall(r"(?:wp-content|wp-includes)/[^\"'\s)<>?#]+", html)))
if out.exists():
    shutil.rmtree(out)
out.mkdir(parents=True)
for rel in assets:
    dest = out / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(get(f'{base}/{rel}'))

(out / 'index.html').write_text(html, encoding='utf-8')
print(f'{len(assets)} files saved to {out}')
