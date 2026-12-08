#!/usr/bin/env bash
# Re-take the dashboard screenshots and render the Fiverr gallery image.
#
#   data-samples/public-data-dashboard/tools/render.sh
#
# Serves the repository locally (so relative links behave as on GitHub Pages), captures the
# dashboard with tools/screenshot.mjs, then renders gallery/compose.html into
# fiverr-gallery/data/public-data-dashboard.png. Needs python3, Node.js 22+ and Chrome
# (set CHROME to the binary if it is not found automatically).
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
repo="$(cd "$here/../.." && pwd)"
shots="$here/screenshots"
gallery_out="$repo/fiverr-gallery/data/public-data-dashboard.png"
port="${PORT:-$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')}"
base="http://127.0.0.1:$port/data-samples/public-data-dashboard"

python3 -m http.server "$port" --bind 127.0.0.1 --directory "$repo" >/dev/null 2>&1 &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null || true' EXIT
for _ in $(seq 50); do
  curl -fs -o /dev/null "$base/" && break
  sleep 0.1
done

shot() { node "$here/tools/screenshot.mjs" "$@"; }

mkdir -p "$shots" "$(dirname "$gallery_out")"
echo "Capturing dashboard screenshots"
shot --url "$base/" --out "$shots/desktop.png" --width 1280 --height 769
shot --url "$base/" --out "$shots/desktop-full.png" --width 1280 --height 769 --full
shot --url "$base/?sector=5630&compare=4711&view=raw" --out "$shots/desktop-compare.png" \
  --width 1280 --height 900 --scroll-to "#filters" --scroll-y 16
shot --url "$base/" --out "$shots/mobile.png" --width 390 --height 844 --scale 2
shot --url "$base/" --out "$shots/mobile-charts.png" --width 390 --height 844 --scale 2 \
  --scroll-to "#trend-title" --scroll-y 32

# The gallery shows the dashboard from its filters down, so the charts fill the frame.
shot --url "$base/" --out "$shots/gallery-desktop.png" --width 1280 --height 769 \
  --scroll-to "#filters" --scroll-y 20
shot --url "$base/" --out "$shots/gallery-mobile.png" --width 390 --height 844 --scale 2 \
  --scroll-to ".kpis" --scroll-y 12

echo "Rendering the gallery image"
shot --url "$base/gallery/compose.html" --out "$gallery_out" --width 1280 --height 769

# Fiverr gallery images must be exactly 1280x769.
python3 - "$gallery_out" <<'PY'
import struct
import sys

with open(sys.argv[1], "rb") as f:
    width, height = struct.unpack(">II", f.read(24)[16:24])
if (width, height) != (1280, 769):
    sys.exit(f"{sys.argv[1]} is {width}x{height}, expected 1280x769")
print(f"{sys.argv[1]}: {width}x{height}")
PY
