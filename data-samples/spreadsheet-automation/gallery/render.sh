#!/usr/bin/env bash
# Renders this sample's Fiverr gallery image and the README screenshots.
#
# Usage:
#   data-samples/spreadsheet-automation/gallery/render.sh
#
# 1. Opens gallery/compose.html at 1280x769 and saves fiverr-gallery/data/spreadsheet-automation.png.
# 2. Screenshots three sections of the web preview (index.html) into screenshots/.
#
# Run `python build.py` first so preview/data.js is current. Needs python3 (for a local static
# server) and Node.js (npx runs chrome-devtools-axi, which drives a headless Chrome).
# If chrome-devtools-axi cannot find Chrome, point CHROME_DEVTOOLS_AXI_EXECUTABLE_PATH at a Chrome binary.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
sample="$(dirname "$here")"
root="$(cd "$sample/../.." && pwd)"
out="$root/fiverr-gallery/data/spreadsheet-automation.png"
shots="$sample/screenshots"

case "${1:-}" in
  "") ;;
  -h|--help) sed -n '2,13p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
  *) echo "Unknown option: $1 (try --help)" >&2; exit 2 ;;
esac
[ -f "$sample/preview/data.js" ] || { echo "No preview data yet: run python build.py first" >&2; exit 1; }

# A named session keeps this run's browser separate from any other chrome-devtools-axi user.
export CHROME_DEVTOOLS_AXI_SESSION="${CHROME_DEVTOOLS_AXI_SESSION:-spreadsheet-automation-gallery}"
axi() { npx -y chrome-devtools-axi "$@" 2>&1 | grep -v '^npm notice' || true; }

port="$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
python3 -m http.server "$port" --bind 127.0.0.1 --directory "$root" >/dev/null 2>&1 &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null || true; axi stop >/dev/null' EXIT
base="http://127.0.0.1:$port/data-samples/spreadsheet-automation"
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

set_viewport() {
  axi emulate --viewport "$1" | grep -Fq "$1" || { echo "Could not set the browser viewport to $1" >&2; exit 1; }
}

# Runs a JavaScript function in the page and prints its result.
run_js() {
  axi eval "$1" | sed -n 's/^result: "\{0,1\}\([^"]*\)"\{0,1\}$/\1/p' | head -1
}

wait_for() {
  local ok
  ok="$(run_js "() => new Promise((resolve) => {
    const start = Date.now();
    (function check() {
      if ($1) return resolve(true);
      if (Date.now() - start > 15000) return resolve(false);
      setTimeout(check, 50);
    })();
  })")"
  [ "$ok" = "true" ] || { echo "$2" >&2; exit 1; }
}

# Screenshot one section of the preview: size the viewport to the section, scroll it to the top.
shoot_section() {
  local selector="$1" file="$2" height
  set_viewport "1280x900x1"
  height="$(run_js "() => document.fonts.ready.then(() => Math.ceil(document.querySelector('$selector').getBoundingClientRect().height) + 48)")"
  [ -n "$height" ] || { echo "Could not measure $selector" >&2; exit 1; }
  set_viewport "1280x${height}x1"
  run_js "() => { const r = document.querySelector('$selector').getBoundingClientRect(); window.scrollTo(0, window.scrollY + r.top - 24); return true; }" >/dev/null
  axi wait 300 >/dev/null
  rm -f "$file"
  axi screenshot "$file" >/dev/null
  check_size "$file" 1280 "$height"
}

axi open about:blank >/dev/null

# The gallery image: 1280x769 at 1x, Fiverr's gallery image size.
set_viewport "1280x769x1"
mkdir -p "$(dirname "$out")" "$shots"
axi open "$base/gallery/compose.html" >/dev/null
wait_for "document.body.dataset.ready" "compose.html did not finish loading"
rm -f "$out"
axi screenshot "$out" >/dev/null
check_size "$out" 1280 769

# README screenshots of the web preview.
set_viewport "1280x900x1"
axi open "$base/index.html" >/dev/null
wait_for "document.querySelector('#report-body table') && document.querySelector('#tidy tbody tr')" "index.html did not finish loading"
shoot_section "#report" "$shots/weekly-report-preview.png"
# Scroll the Jobs grid sideways to show the worked-out columns and payment flags.
# It stops where column F starts, so no column is cut in half behind the frozen Job no column.
run_js "() => {
  const s = document.querySelector('#jobs').closest('.sheet__scroll');
  const row = document.querySelector('#jobs tbody tr').children;
  s.scrollLeft += row[6].getBoundingClientRect().left - row[1].getBoundingClientRect().right;
  return true;
}" >/dev/null
shoot_section "section[aria-labelledby=jobs-title]" "$shots/jobs-needs-action.png"
run_js "() => { document.getElementById('run-tidy').click(); return true; }" >/dev/null
shoot_section "section[aria-labelledby=gs-title]" "$shots/tidy-pasted-rows.png"
