#!/usr/bin/env bash
# Renders this sample's Fiverr gallery image.
#
# Usage:
#   data-samples/data-cleaning-automation/gallery/render.sh
#
# 1. Screenshots the top of the generated report (report/index.html) to gallery/report-desktop.png.
# 2. Opens gallery/compose.html at 1280x769 and saves fiverr-gallery/data/data-cleaning-automation.png.
#
# Run `python clean.py` first so the report is current. Needs python3 (for a local static
# server) and Node.js (npx runs chrome-devtools-axi, which drives a headless Chrome).
# If chrome-devtools-axi cannot find Chrome, point CHROME_DEVTOOLS_AXI_EXECUTABLE_PATH at a Chrome binary.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
sample="$(dirname "$here")"
root="$(cd "$sample/../.." && pwd)"
out="$root/fiverr-gallery/data/data-cleaning-automation.png"

case "${1:-}" in
  "") ;;
  -h|--help) sed -n '2,13p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
  *) echo "Unknown option: $1 (try --help)" >&2; exit 2 ;;
esac
[ -f "$sample/report/index.html" ] || { echo "No report yet: run python clean.py first" >&2; exit 1; }

# A named session keeps this run's browser separate from any other chrome-devtools-axi user.
export CHROME_DEVTOOLS_AXI_SESSION="${CHROME_DEVTOOLS_AXI_SESSION:-data-cleaning-gallery}"
axi() { npx -y chrome-devtools-axi "$@" 2>&1 | grep -v '^npm notice' || true; }

port="$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
python3 -m http.server "$port" --bind 127.0.0.1 --directory "$root" >/dev/null 2>&1 &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null || true; axi stop >/dev/null' EXIT
base="http://127.0.0.1:$port/data-samples/data-cleaning-automation"
for _ in $(seq 50); do
  curl -sf -o /dev/null "$base/gallery/compose.html" && break
  sleep 0.1
done

# Fails unless the PNG at $1 is exactly $2 x $3 pixels.
check_size() {
  python3 - "$@" <<'PY'
import struct, sys
path, want_w, want_h = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
with open(path, "rb") as f:
    head = f.read(24)
w, h = struct.unpack(">II", head[16:24])
if (w, h) != (want_w, want_h):
    sys.exit(f"{path} is {w}x{h}, expected {want_w}x{want_h}")
print(f"{path} ({w}x{h})")
PY
}

# Deletes $1, screenshots the page to it and checks its size, so a failed capture never leaves an old file.
shoot() {
  rm -f "$1"
  axi screenshot "$1" >/dev/null
  check_size "$@"
}

set_viewport() {
  axi emulate --viewport "$1" | grep -Fq "$1" || { echo "Could not set the browser viewport to $1" >&2; exit 1; }
}

# Runs a JavaScript function in the page and fails with message $2 unless it returns true.
expect_true() {
  axi eval "$1" | grep -Eq 'result: "?true' || { echo "$2" >&2; exit 1; }
}

axi open about:blank >/dev/null

# The report's first screen, at the height the browser frame in compose.html shows (1280 x 1134 at 1x).
set_viewport "1280x1134x1"
axi open "$base/report/" >/dev/null
expect_true '() => document.fonts.ready.then(() => { window.scrollTo(0, 0); return true; })' "The report did not load"
axi wait 500 >/dev/null
shoot "$here/report-desktop.png" 1280 1134

# The gallery image: 1280x769 at 1x, Fiverr's gallery image size.
set_viewport "1280x769x1"
mkdir -p "$(dirname "$out")"
axi open "$base/gallery/compose.html" >/dev/null
expect_true '() => new Promise((resolve) => {
  const start = Date.now();
  (function check() {
    if (document.body.dataset.ready) return resolve(true);
    if (Date.now() - start > 15000) return resolve(false);
    setTimeout(check, 50);
  })();
})' "compose.html did not finish loading"
shoot "$out" 1280 769
