#!/usr/bin/env bash
# Renders this sample's Fiverr gallery image.
#
# Usage:
#   data-samples/web-scraping/gallery/render.sh
#
# Opens gallery/compose.html at 1280x769 and saves fiverr-gallery/data/web-scraping.png.
# The composition reads output/changes.csv and output/run_log.json, so run scrape.py first.
# Needs python3 (for a local static server) and Node.js (npx runs chrome-devtools-axi,
# which drives a headless Chrome). If chrome-devtools-axi cannot find Chrome, point
# CHROME_DEVTOOLS_AXI_EXECUTABLE_PATH at a Chrome binary.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
sample="$(dirname "$here")"
root="$(cd "$sample/../.." && pwd)"
out="$root/fiverr-gallery/data/web-scraping.png"

case "${1:-}" in
  "") ;;
  -h|--help) sed -n '2,12p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
  *) echo "Unknown option: $1 (try --help)" >&2; exit 2 ;;
esac
[ -f "$sample/output/changes.csv" ] || { echo "No output yet: run python scrape.py first" >&2; exit 1; }

# A named session keeps this run's browser separate from any other chrome-devtools-axi user.
export CHROME_DEVTOOLS_AXI_SESSION="${CHROME_DEVTOOLS_AXI_SESSION:-web-scraping-gallery}"
axi() { npx -y chrome-devtools-axi "$@" 2>&1 | grep -v '^npm notice' || true; }

port="$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
python3 -m http.server "$port" --bind 127.0.0.1 --directory "$root" >/dev/null 2>&1 &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null || true; axi stop >/dev/null' EXIT
base="http://127.0.0.1:$port/data-samples/web-scraping"
for _ in $(seq 50); do
  curl -sf -o /dev/null "$base/gallery/compose.html" && break
  sleep 0.1
done

axi open about:blank >/dev/null
axi emulate --viewport "1280x769x1" | grep -Fq "1280x769x1" || { echo "Could not set the browser viewport" >&2; exit 1; }
axi open "$base/gallery/compose.html" >/dev/null
axi eval '() => new Promise((resolve) => {
  const start = Date.now();
  (function check() {
    if (document.body.dataset.ready) return resolve(true);
    if (Date.now() - start > 15000) return resolve(false);
    setTimeout(check, 50);
  })();
})' | grep -Eq 'result: "?true' || { echo "compose.html did not finish loading" >&2; exit 1; }

mkdir -p "$(dirname "$out")"
rm -f "$out"
axi screenshot "$out" >/dev/null

# Fiverr's gallery image size is 1280x769: fail loudly on anything else.
python3 - "$out" <<'PY'
import struct, sys
path = sys.argv[1]
with open(path, "rb") as f:
    w, h = struct.unpack(">II", f.read(24)[16:24])
if (w, h) != (1280, 769):
    sys.exit(f"{path} is {w}x{h}, expected 1280x769")
print(f"{path} ({w}x{h})")
PY
