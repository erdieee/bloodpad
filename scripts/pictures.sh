#!/bin/sh
# pictures.sh [PROGRAM]: makes the pictures of the README again, after the app or its default layout changed. Default program: build/Bloodpad.
#   assets/logo/header.svg, wordmark.svg    the animated header and the name
#   docs/images/*.png                       windows, drawn by the app itself with its default layout, and the picture of the layout
#   docs/images/demo.gif                    the film for the README, smaller and without sound
#   build/video/bloodpad.mp4                the film with sound, 1920 x 1080. Not part of the repository.
#   build/video/bloodpad-tall.mp4           the same for a phone, 1080 x 1350. Not part of the repository.
# Opens no window and records no screen. Needs python3 (3.11 or later) with Pillow and numpy, and ffmpeg. Takes a few minutes; JOBS=2 leaves more
# of the Mac to others.
set -eu

say() { printf '%s\n' "$*"; }
fail() { printf 'pictures: %s\n' "$*" >&2; exit 1; }

root=$(cd "$(dirname "$0")/.." && pwd)
program=${1-$root/build/Bloodpad}
source=$root/docs/images/src
images=$root/docs/images
video=$root/build/video

[ -x "$program" ] || fail "$program is missing. Build it first: \"\$BLOOD_BIN\" build app --release -o build/Bloodpad"
command -v ffmpeg >/dev/null || fail "ffmpeg is missing."
python3 -c 'import sys, PIL, numpy; sys.exit(sys.version_info < (3, 11))' 2>/dev/null || fail "python3 with Pillow and numpy is missing, or older than 3.11."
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
scenes = {"zones": "settings", "zones-taps": "button", "app-list": "apps", "places": "places", "ready": "ready", "macro-side": "macro", "learn": "learn", "viewer": "viewer"}
both = {scene + end: f"{name}-{look}" for scene, name in scenes.items() for end, look in (("", "dark"), ("-light", "light"))}
for name, to in both.items():
    # 256 colours are enough for these windows, and make the files a third as large.
    Image.open(app / f"{name}.png").convert("RGB").quantize(256, dither=Image.Dither.NONE).save(images / f"{to}.png", optimize=True)
PY
python3 "$source/layout.py" "$images/layout.png"

mkdir -p "$video"
python3 "$source/beat.py" "$work/beat.wav"

# film SHAPE OUT.mp4: draws the frames and puts the sound to them.
film() {
    say "Drawing the film: $1"
    python3 "$source/film.py" "$1" "$work/$1"
    ffmpeg -v error -y -framerate 60 -i "$work/$1/frame-%04d.png" -i "$work/beat.wav" -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p \
        -vf scale=out_color_matrix=bt709 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:a aac -b:a 192k -shortest \
        -movflags +faststart -map_metadata -1 "$2"
}
film tall "$video/bloodpad-tall.mp4"
rm -rf "$work/tall"
film wide "$video/bloodpad.mp4"
rm -rf "$work/wide"

say "Drawing the film for the README"
python3 "$source/film.py" gif "$work/gif"
ffmpeg -v error -y -framerate 15 -i "$work/gif/frame-%04d.png" -filter_complex \
    "scale=840:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=24:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle" \
    "$images/demo.gif"

size=$(stat -f %z "$images/demo.gif")
[ "$size" -lt 3000000 ] || fail "demo.gif is larger than 3 MB."
ls -l "$images"/*.png "$images/demo.gif" "$root/assets/logo/header.svg" "$video"/*.mp4 | awk '{ printf "%8d  %s\n", $5, $NF }' | sed "s|$root/||"
