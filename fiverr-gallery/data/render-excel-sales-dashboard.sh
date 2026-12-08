#!/usr/bin/env bash
# Renders fiverr-gallery/data/excel-sales-dashboard.png (1280x769) from excel-sales-dashboard.html.
#
# Needs python3 (for a local static server) and a Chrome or Chromium binary for a headless
# screenshot. Set CHROME to its path if it is not on PATH as google-chrome or chromium.
# Run data-samples/excel-sales-dashboard/build.py first if the data has changed.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(cd "$here/../.." && pwd)"
chrome="${CHROME:-$(command -v google-chrome || command -v chromium || command -v chromium-browser || true)}"
[ -n "$chrome" ] || { echo "Set CHROME to a Chrome or Chromium binary" >&2; exit 1; }

port="${PORT:-8765}"
python3 -m http.server "$port" --bind 127.0.0.1 --directory "$root" >/dev/null 2>&1 &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null || true' EXIT
sleep 1

"$chrome" --headless --disable-gpu --no-sandbox --hide-scrollbars --force-device-scale-factor=1 \
  --virtual-time-budget=5000 --window-size=1280,769 \
  --screenshot="$here/excel-sales-dashboard.png" \
  "http://127.0.0.1:$port/fiverr-gallery/data/excel-sales-dashboard.html" 2>/dev/null
echo "Wrote $here/excel-sales-dashboard.png"
