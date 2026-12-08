#!/usr/bin/env bash
# Regenerates the Fiverr gig gallery images in this folder.
#
# Usage:
#   fiverr-gallery/render.sh              # render 01-restaurant.png, 02-trades.png, 03-personal-brand.png from shots/
#   fiverr-gallery/render.sh --recapture  # first re-capture the two fresh shots (see README), then render
#
# Needs python3 (for a local static server) and Node.js (npx runs chrome-devtools-axi,
# which drives a headless Chrome). Nothing is installed into the repository.
# If chrome-devtools-axi cannot find Chrome, point CHROME_DEVTOOLS_AXI_EXECUTABLE_PATH at a Chrome binary.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(dirname "$here")"

recapture=false
case "${1:-}" in
  "") ;;
  --recapture) recapture=true ;;
  -h|--help) sed -n '2,10p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
  *) echo "Unknown option: $1 (try --help)" >&2; exit 2 ;;
esac

if $recapture; then
  for site in trades personal-brand; do
    [ -f "$root/$site/index.html" ] || { echo "--recapture needs the $site/ demo site in the repository" >&2; exit 1; }
  done
fi

# A named session keeps this run's browser separate from any other chrome-devtools-axi user.
export CHROME_DEVTOOLS_AXI_SESSION="${CHROME_DEVTOOLS_AXI_SESSION:-fiverr-gallery}"
axi() { npx -y chrome-devtools-axi "$@" 2>&1 | grep -v '^npm notice' || true; }

# Serve the repository root so compose.html can reach ../hub/fonts and the demo sites.
port="$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
python3 -m http.server "$port" --bind 127.0.0.1 --directory "$root" >/dev/null 2>&1 &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null || true; axi stop >/dev/null' EXIT
base="http://127.0.0.1:$port"
for _ in $(seq 50); do
  curl -sf -o /dev/null "$base/fiverr-gallery/compose.html" && break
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

# Deletes $1, screenshots the page to it and checks it is exactly $2 x $3 pixels,
# so a failed capture can never leave an older file in place.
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

if $recapture; then
  # Trades desktop hero, 1280x769. Its header and hero buttons show the demo's placeholder
  # phone number, and Fiverr rejects gallery images with contact details, so for this capture
  # only those labels read "Call us". The trades site itself is not changed.
  set_viewport "1280x769x1"
  axi open "$base/trades/" >/dev/null
  expect_true '() => document.fonts.ready.then(() => {
    for (const btn of document.querySelectorAll(".header__call, .hero__call")) {
      const label = [...btn.childNodes].filter((n) => n.nodeType === Node.TEXT_NODE && n.textContent.trim()).pop();
      if (!label) return false;
      label.textContent = "Call us";
    }
    window.scrollTo(0, 0);
    return [...document.querySelectorAll("header, .hero")].every((el) => !/\d{3} \d{4}/.test(el.innerText));
  })' "A phone number is still visible in the trades header or hero"
  axi wait 800 >/dev/null
  shoot "$here/shots/trades-desktop.png" 1280 769

  # Personal brand phone view at a full 390x844 phone screen (2x), so it fills the phone frame.
  # At the top of the page the screen would end partway through the first hero button, so the
  # capture scrolls down to the hero photo. Most of the spare space goes below the buttons, clear of
  # the phone frame's rounded corners.
  set_viewport "390x844x2,mobile,touch"
  axi open "$base/personal-brand/" >/dev/null
  expect_true '() => document.fonts.ready.then(() => {
    const top = document.querySelector(".hero__media").getBoundingClientRect().top + window.scrollY;
    const bottom = document.querySelector(".hero__ctas").getBoundingClientRect().bottom + window.scrollY;
    window.scrollTo(0, Math.round(top - (window.innerHeight - (bottom - top)) / 4));
    return top >= window.scrollY && bottom <= window.scrollY + window.innerHeight;
  })' "The personal brand hero photo and buttons do not fit on one phone screen"
  axi wait 800 >/dev/null
  shoot "$here/shots/personal-brand-mobile.png" 780 1688
fi

# Gallery images: 1280x769 at 1x, Fiverr's gallery image size.
set_viewport "1280x769x1"
n=0
for site in restaurant trades personal-brand; do
  n=$((n + 1))
  out="$here/0$n-$site.png"
  axi open "$base/fiverr-gallery/compose.html?site=$site" >/dev/null
  expect_true '() => new Promise((resolve) => {
    const start = Date.now();
    (function check() {
      if (document.body.dataset.ready) return resolve(true);
      if (Date.now() - start > 15000) return resolve(false);
      setTimeout(check, 50);
    })();
  })' "compose.html did not finish loading for $site"
  shoot "$out" 1280 769
done
