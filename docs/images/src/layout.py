#!/usr/bin/env python3
"""Draws the default layout with its names, for the README: layout.py FILE.png

Zones come from docs/samples/layout.toml. Needs Pillow and the system font of macOS.
"""
import math
import pathlib
import sys
import tomllib

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[3]
SS = 2
BG, BODY, TEXT, MUTED = (0x14, 0x12, 0x13), (0x24, 0x20, 0x22), (0xF6, 0xF1, 0xEF), (0xB0, 0xA5, 0xA8)
RED, CREAM = (0xE0, 0x21, 0x3A), (0xFF, 0xF1, 0xE6)
WIDE, TALL = 1500, 640
PAD = (330, 60, 1170, 577)
# As the app writes them, see `label` in app/words.blood.
LABELS = {"play_pause": "Play / pause", "undo_redo": "Undo / redo", "screenshot_window": "Window shot"}
# What a slider from left to right does.
LYING = {"apps": "switch apps"}


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def font(size, weight=500):
    f = ImageFont.truetype("/System/Library/Fonts/SFNS.ttf", round(size * SS))
    axes = f.get_variation_axes()
    values = []
    for axis in axes:
        name = axis["name"].decode() if isinstance(axis["name"], bytes) else axis["name"]
        if name == "Weight":
            values.append(weight)
        elif name == "Optical Size":
            values.append(min(max(size, axis["minimum"]), axis["maximum"]))
        else:
            values.append(axis["default"])
    f.set_variation_by_axes(values)
    return f


class Paint:
    """Draws in the pixels of the finished picture, with see-through colours."""

    def __init__(self, image):
        self.image = image

    def on(self, box, body):
        x0, y0, x1, y1 = (math.floor(box[0] - 4), math.floor(box[1] - 4), math.ceil(box[2] + 4), math.ceil(box[3] + 4))
        layer = Image.new("RGBA", ((x1 - x0) * SS, (y1 - y0) * SS))
        body(ImageDraw.Draw(layer), lambda x, y: ((x - x0) * SS, (y - y0) * SS))
        self.image.alpha_composite(layer, (max(x0, 0) * SS, max(y0, 0) * SS), (max(-x0, 0) * SS, max(-y0, 0) * SS))

    def box(self, box, radius, fill, line=None, width=0.0, alpha=1.0):
        def body(d, at):
            ink = lambda c: None if c is None else tuple(c[:3]) + (round((c[3] if len(c) > 3 else 255) * alpha),)
            d.rounded_rectangle([*at(box[0], box[1]), *at(box[2], box[3])], radius * SS, ink(fill), ink(line), round(width * SS))
        self.on(box, body)

    def stroke(self, points, color, width, alpha=1.0):
        if len(points) < 2:
            return
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        c, r = tuple(color) + (round(255 * alpha),), width / 2

        def body(d, at):
            d.line([at(*p) for p in points], c, round(width * SS), "curve")
            for p in (points[0], points[-1]):
                d.ellipse([*at(p[0] - r, p[1] - r), *at(p[0] + r, p[1] + r)], c)
        self.on((min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r), body)

    def words(self, x, y, text, size, color, weight=500, anchor="mm", alpha=1.0):
        face = font(size, weight)
        wide = face.getlength(text) / SS
        left = x - wide / 2 if anchor[0] == "m" else x - wide if anchor[0] == "r" else x
        c = tuple(color) + (round(255 * alpha),)
        self.on((left - 4, y - size, left + wide + 4, y + size), lambda d, at: d.text(at(x, y), text, c, face, anchor))


def layer_zones():
    layout = tomllib.loads((ROOT / "docs/samples/layout.toml").read_text())
    # Buttons last: they lie over sliders.
    return sorted(layout["layer"]["media"]["zone"].items(), key=lambda z: z[1]["kind"] == "button")


def on_pad(x, y):
    return PAD[0] + 6 + x * (PAD[2] - PAD[0] - 12), PAD[1] + 6 + y * (PAD[3] - PAD[1] - 12)


def layout_picture(path):
    """The trackpad with what each part does."""
    image = Image.new("RGBA", (WIDE * SS, TALL * SS))
    p = Paint(image)
    p.box((1, 1, WIDE - 1, TALL - 1), 32, BG, (0x42, 0x3A, 0x3D), 2)
    p.box(PAD, 26, BODY, (0x42, 0x3A, 0x3D), 2)
    for name, z in layer_zones():
        x, y, w, h = z["rect"]
        a, b = on_pad(x, y)
        c, d = on_pad(x + w, y + h)
        sort = z["kind"]
        lies_down = sort == "slider" and w > h
        p.box((a + 3, b + 3, c - 3, d - 3), 12, mix(BODY, RED, 0.10 if sort == "draw" else 0.24), mix(BODY, RED, 0.67), 1.5)
        mx, my = (a + c) / 2, (b + d) / 2
        if sort == "button":
            p.words(mx, my, LABELS.get(name, name.replace("_", " ").capitalize()), 20, TEXT)
        elif lies_down:
            # Buttons lie over its middle, so its arrows are at the ends and its words below the trackpad.
            for x, way in ((a + 42, -1), (c - 42, 1)):
                p.stroke([(x + way * 4, my - 11), (x + way * 16, my), (x + way * 4, my + 11)], CREAM, 5)
                p.stroke([(x - way * 14, my), (x + way * 14, my)], CREAM, 5)
            p.words(mx, PAD[3] + 32, f"Slide left or right: {LYING[z['controls']]}", 21, MUTED, 400)
        elif sort == "slider":
            for way in (-1, 1):
                p.stroke([(mx - 11, my + way * 78), (mx, my + way * 90), (mx + 11, my + way * 78)], CREAM, 5)
            p.stroke([(mx, my - 88), (mx, my + 88)], CREAM, 5)
            left = x < 0.5
            tx, anchor = (PAD[0] - 28, "rm") if left else (PAD[2] + 28, "lm")
            p.words(tx, my - 15, z["controls"].capitalize(), 30, TEXT, 650, anchor)
            p.words(tx, my + 21, "Slide up or down", 21, MUTED, 400, anchor)
        else:
            p.words(mx, b + 33, "Draw here", 28, TEXT, 650)
            left, right, up, down = mx - 120, mx + 120, b + 98, b + 216
            p.stroke([(left + 34 * math.cos(i * math.pi / 40), up + 34 * math.sin(i * math.pi / 40)) for i in range(81)], RED, 6)
            p.stroke([(right - 37, up + 3), (right - 13, up + 31), (right + 37, up - 32)], RED, 6)
            p.stroke([(left - 32, down - 32), (left + 32, down - 32), (left + 32, down + 32), (left - 32, down + 32), (left - 32, down - 32)], RED, 6)
            p.stroke([(right, down - 32), (right + 38, down + 32), (right - 38, down + 32), (right, down - 32)], RED, 6)
            for x, y, text in ((left, up, "Opens Safari"), (right, up, "New note"), (left, down, "Side by side"), (right, down, "Copy to note")):
                p.words(x, y + 54, text, 20, MUTED, 400)
    image.resize((WIDE, TALL), Image.LANCZOS).save(path)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    layout_picture(sys.argv[1])


if __name__ == "__main__":
    main()
