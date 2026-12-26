#!/usr/bin/env python3
"""Makes the animated header (assets/logo/header.svg) and the still wordmark (assets/logo/wordmark.svg).

    python3 docs/images/src/header.py            writes both files
    python3 docs/images/src/header.py --at 1.2   prints the header, stopped after 1.2 seconds, to look at one frame

Only CSS moves, because GitHub shows the file as an image. Without animation, or with "reduce motion", it is the finished logo.
"""
import math
import pathlib
import sys

RED, CREAM, DARK = "#e0213a", "#fff1e6", "#1d0c10"
LOGO = pathlib.Path(__file__).resolve().parents[3] / "assets" / "logo"

# The drop, with the numbers of icon.svg. The dot at its end is the finger that drew it.
DROP = "M512 236L679 503A196 196 0 1 1 345 503L388 434"
DROP_START, DROP_SECONDS = 0.5, 1.5
FRAMES = 40

# The letters: one line of even width, circles and stems, as if drawn with the same finger. The baseline is y = 0.
R, TALL = 54, 170


def letters():
    """Name, path and where it starts, one after the other."""
    o = f"M{2 * R} {-R}a{R} {R} 0 1 0 {-2 * R} 0a{R} {R} 0 1 0 {2 * R} 0"
    shapes = {
        "B": (f"M0 0V{-TALL}H40a39 39 0 0 1 0 78H0H48a46 46 0 0 1 0 92Z", 94),
        "l": (f"M0 {-TALL}V0", 0),
        "o": (o, 2 * R),
        "d": (o + f"M{2 * R} {-TALL}V0", 2 * R),
        "p": (f"M0 {-R}a{R} {R} 0 1 1 {2 * R} 0a{R} {R} 0 1 1 {-2 * R} 0M0 {-2 * R}V{TALL - 2 * R}", 2 * R),
        "a": (o + f"M{2 * R} {-2 * R}V0", 2 * R),
    }
    # Space after each letter, by the shapes that face each other: straight sides need more than round ones.
    gaps = [52, 52, 44, 44, 60, 44, 52, 0]
    x, out = 0, []
    for name, gap in zip("Bloodpad", gaps):
        path, width = shapes[name]
        out.append((path, x))
        x += width + gap
    return out, x


def drop_point(part):
    """Where the finger is after `part` of the way along the drop, from 0 to 1."""
    cx, cy, r = 512, 503 + math.sqrt(196**2 - 167**2), 196
    a0 = math.atan2(503 - cy, 679 - cx)
    a1 = math.atan2(503 - cy, 345 - cx) + 2 * math.pi
    legs = [math.hypot(679 - 512, 503 - 236), r * (a1 - a0), math.hypot(388 - 345, 434 - 503)]
    way = part * sum(legs)
    if way <= legs[0]:
        t = way / legs[0]
        return 512 + 167 * t, 236 + 267 * t
    way -= legs[0]
    if way <= legs[1]:
        a = a0 + way / r
        return cx + r * math.cos(a), cy + r * math.sin(a)
    t = min((way - legs[1]) / legs[2], 1)
    return 345 + 43 * t, 503 - 69 * t


def ease(t):
    return t * t * (3 - 2 * t)


def num(x):
    return f"{x:.1f}".rstrip("0").rstrip(".")


def header(stop=None):
    word, width = letters()
    scale, k = 0.66, 0.36
    drop_w = (708 - 316 + 72) * k
    left = (1200 - drop_w - 62 - width * scale) / 2
    finger, line = [], []
    for i in range(FRAMES + 1):
        at, part = i / FRAMES, ease(i / FRAMES)
        x, y = drop_point(part)
        finger.append(f"{num(at * 100)}%{{transform:translate({num(x - 388)}px,{num(y - 434)}px)}}")
        line.append(f"{num(at * 100)}%{{stroke-dashoffset:{1 - part:.3f}}}")

    def play(name, seconds, start, how="linear"):
        frozen = "" if stop is None else " paused"
        return f"animation:{name} {seconds}s {how} {num2(start - (stop or 0))}s both{frozen}"

    def num2(x):
        return f"{x:.2f}".rstrip("0").rstrip(".")

    begin = DROP_START + DROP_SECONDS
    each = "".join(f".w path:nth-child({i + 1}){{{play('w', 0.55, begin + 0.1 + i * 0.09, 'cubic-bezier(.3,0,.2,1)')}}}" for i in range(len(word)))
    paths = "\n".join(f'<path pathLength="1" d="{d}" transform="translate({x} 0)"/>' for d, x in word)
    word_x = left + drop_w + 62
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 340" role="img" aria-labelledby="t"><title id="t">Bloodpad</title>
<style>
.d,.w{{fill:none;stroke-linecap:round;stroke-linejoin:round}}
.d{{stroke:{RED};stroke-width:72}}
.w{{stroke:{CREAM};stroke-width:27}}
@media (prefers-reduced-motion:no-preference){{
.d{{stroke-dasharray:1 2;{play('d', DROP_SECONDS, DROP_START)},{play('s', 0.01, DROP_START)[10:]}}}
.f{{{play('f', DROP_SECONDS, DROP_START)}}}
.t{{transform-origin:388px 434px;{play('t', 0.35, 0.1, 'ease-out')}}}
.w path{{stroke-dasharray:1 2}}
{each}
}}
@keyframes s{{from{{opacity:0}}}}
@keyframes t{{from{{opacity:0;transform:scale(1.7)}}}}
@keyframes w{{0%{{stroke-dashoffset:1;opacity:0}}12%{{opacity:1}}100%{{stroke-dashoffset:0;opacity:1}}}}
@keyframes d{{{''.join(line)}}}
@keyframes f{{{''.join(finger)}}}
</style>
<rect x="1" y="1" width="1198" height="338" rx="40" fill="{DARK}" stroke="#4a2029" stroke-width="2"/>
<g transform="translate({num(left - (316 - 36) * k)} {num(170 - 502 * k)}) scale({k})">
<path class="d" pathLength="1" d="{DROP}"/>
<g class="f"><circle class="t" cx="388" cy="434" r="74" fill="{CREAM}"/></g>
</g>
<g class="w" transform="translate({num(word_x)} 218) scale({scale})">
{paths}
</g></svg>
"""


def wordmark():
    word, width = letters()
    paths = "\n".join(f'<path d="{d}" transform="translate({x} 0)"/>' for d, x in word)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="-14 -184 {width + 28} 260"><title>Bloodpad</title>
<g fill="none" stroke="{RED}" stroke-width="27" stroke-linecap="round" stroke-linejoin="round">
{paths}
</g></svg>
"""


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--at":
        print(header(float(sys.argv[2])))
    elif len(sys.argv) == 1:
        (LOGO / "header.svg").write_text(header())
        (LOGO / "wordmark.svg").write_text(wordmark())
    else:
        sys.exit(__doc__)
