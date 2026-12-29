#!/bin/sh
# pictures.sh [PROGRAM]: makes the pictures of the README again, after the app or its default layout changed. Default program: build/Bloodpad.
#   assets/logo/header.svg, wordmark.svg    the animated header and the name
#   docs/images/*.png                       windows, drawn by the app itself with its default layout, and the picture of the layout
# docs/images/demo.webp, the film, is made with Bloodshot and not by this script.
# Opens no window and records no screen. Needs python3 (3.11 or later) with Pillow.
set -eu

say() { printf '%s\n' "$*"; }
fail() { printf 'pictures: %s\n' "$*" >&2; exit 1; }

root=$(cd "$(dirname "$0")/.." && pwd)
program=${1-$root/build/Bloodpad}
source=$root/docs/images/src
images=$root/docs/images

[ -x "$program" ] || fail "$program is missing. Build it first: \"\$BLOOD_BIN\" build app --release -o build/Bloodpad"
python3 -c 'import sys, PIL; sys.exit(sys.version_info < (3, 11))' 2>/dev/null || fail "python3 with Pillow is missing, or older than 3.11."
export PYTHONDONTWRITEBYTECODE=1

work=$(mktemp -d "${TMPDIR:-/tmp}/bloodpad-pictures.XXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 130' INT TERM HUP
mkdir "$work/config" "$work/app"

say "Drawing the header"
python3 "$source/header.py"

say "Drawing the windows"
# A new folder, so the app shows its default layout and nobody's own.
"$program" --pictures "$work/config" "$work/app" || fail "The app could not draw all of its pictures."
python3 - "$work/app" "$images" <<'PY'
import pathlib, sys
from PIL import Image

app, images = map(pathlib.Path, sys.argv[1:])
scenes = {"zones": "settings", "zones-taps": "button", "actions-mac": "actions", "app-list": "apps", "places": "places", "ready": "ready", "macro-side": "macro", "learn": "learn", "viewer": "viewer"}
both = {scene + end: f"{name}-{look}" for scene, name in scenes.items() for end, look in (("", "dark"), ("-light", "light"))}
for name, to in both.items():
    # 256 colours are enough for these windows, and make the files a third as large.
    Image.open(app / f"{name}.png").convert("RGB").quantize(256, dither=Image.Dither.NONE).save(images / f"{to}.png", optimize=True)
# The popup is always dark. Only the card, without the empty part of its window.
row = Image.open(app / "overlay-switch.png")
row.crop(row.getbbox()).save(images / "switch.png", optimize=True)
PY
python3 "$source/layout.py" "$images/layout.png"

ls -l "$images"/*.png "$root/assets/logo/header.svg" | awk '{ printf "%8d  %s\n", $5, $NF }' | sed "s|$root/||"
