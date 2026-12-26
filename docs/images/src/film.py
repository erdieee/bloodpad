#!/usr/bin/env python3
"""Draws the film: every scene of the video, cut to the beat that beat.py plays.

    film.py wide|tall OUT                 writes every frame into OUT, as frame-0001.png and so on
    film.py gif OUT                       writes every fourth frame, with ink and camera standing still: that makes a GIF smaller
    film.py wide|tall OUT --sheet FILE    writes one frame every half second, as one picture
    film.py wide|tall OUT --at 1.5,8      writes only the frames at these beats

An animation and not a recording: a small note in the picture says so. It shows only what docs/config.md says that the app can do. The key and the
default layout stand once, right below; the ready-made pads come from docs/samples/pads. The icons are those of Apple's apps on this Mac.
Needs Pillow and the system fonts of macOS.
"""
import functools
import math
import multiprocessing
import os
import pathlib
import random
import subprocess
import sys
import tempfile
import tomllib

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from header import drop_point, letters

# What the app has by default. Change it here when it changes there.
KEY_SIGN, KEY_NAME, KEY_CODE = "⌥", "option", "left_option"
# Name, kind, left, top, width, height, what stands on it. Buttons lie over sliders.
PAD = [
    ("brightness", "slider", 0.0, 0.0, 0.1, 1.0, "sun"),
    ("volume", "slider", 0.9, 0.0, 0.1, 1.0, "speaker"),
    ("draw", "draw", 0.2, 0.2, 0.6, 0.8, "DRAW HERE"),
    ("previous", "button", 0.0, 0.0, 0.33, 0.18, "previous"),
    ("play", "button", 0.33, 0.0, 0.34, 0.18, "playpause"),
    ("next", "button", 0.67, 0.0, 0.33, 0.18, "next"),
]
PAD_SHAPE = 124.8 / 76.8
ROOT = pathlib.Path(__file__).resolve().parents[3]

# 28 frames are one beat: 128.6 beats a minute, and quarter beats are whole frames.
FPS, BEAT, BEATS = 60, 28, 44
SIZES = {"wide": (1920, 1080), "tall": (1080, 1350), "gif": (1920, 1080)}

BLACK, RED, HOT, CREAM = (10, 10, 10), (220, 31, 58), (255, 66, 88), (255, 243, 236)
DEEP, BODY, LINE, GREY = (92, 16, 30), (24, 19, 21), (62, 50, 54), (150, 138, 140)


# Time

def ease(t):
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def back(t):
    """Goes a little too far, then settles."""
    t = min(max(t, 0.0), 1.0) - 1
    return 1 + 2.7 * t**3 + 1.7 * t**2


def lerp(a, b, t):
    return a + (b - a) * t


def mix(a, b, t):
    return tuple(round(lerp(x, y, min(max(t, 0), 1))) for x, y in zip(a, b))


# Ink: shapes with a wet, uneven edge

@functools.lru_cache(None)
def noise(size, amount):
    """Soft clouds around 128, larger than the picture so that they can be moved."""
    rnd = random.Random(7)
    w, h = size
    out = Image.new("L", (w + 400, h + 400), 128)
    for cell, part in ((34, 0.62), (9, 0.38)):
        gw, gh = out.width // cell + 3, out.height // cell + 3
        grid = Image.frombytes("L", (gw, gh), rnd.randbytes(gw * gh)).resize((gw * cell, gh * cell), Image.BICUBIC).crop((0, 0, *out.size))
        out = ImageChops.add(out, grid.point(lambda v, p=part: round(128 + (v - 128) * p * amount / 100)), 1, -128)
    return out


SHARP = {k: [min(max(round((v - 128) * k + 128), 0), 255) for v in range(256)] for k in (3, 5, 9)}


@functools.lru_cache(256)
def face(size, width=100, weight=1000):
    f = ImageFont.truetype("/System/Library/Fonts/SFNS.ttf", size)
    f.set_variation_by_axes([width, 96, 400, weight])
    return f


@functools.lru_cache(64)
def mono(size, weight=700):
    f = ImageFont.truetype("/System/Library/Fonts/SFNSMono.ttf", size)
    f.set_variation_by_axes([weight, weight])
    return f


@functools.lru_cache(2048)
def fitted(text, w, h, weight, most):
    """The font whose capitals are `h` high and whose width makes `text` as wide as `w`: the letters stretch and squeeze."""
    size = max(round(h / 0.705), 8)
    low, high = 30, most
    if face(size, low, weight).getlength(text) > w:
        while size > 8 and face(size, low, weight).getlength(text) > w:
            size -= max(size // 40, 1)
        return face(size, low, weight)
    for _ in range(6):
        middle = (low + high) / 2
        if ImageFont.FreeTypeFont.getlength(face(size, round(middle), weight), text) > w:
            high = middle
        else:
            low = middle
    return face(size, round(low), weight)


@functools.lru_cache(None)
def app_icon(name, size):
    """The icon of one of Apple's apps, as macOS has it."""
    for folder in ("/System/Applications", "/System/Cryptexes/App/System/Applications", "/System/Library/CoreServices"):
        found = sorted(pathlib.Path(folder, f"{name}.app/Contents/Resources").glob("*.icns"))
        found.sort(key=lambda f: not f.name.startswith(("AppIcon", "ApplicationIcon", name)))
        if found:
            with tempfile.TemporaryDirectory() as work:
                to = pathlib.Path(work, "icon.png")
                subprocess.run(["sips", "-s", "format", "png", str(found[0]), "--out", str(to)], check=True, capture_output=True)
                return Image.open(to).convert("RGBA").resize((size, size), Image.LANCZOS)
    raise FileNotFoundError(f"There is no icon of {name} on this Mac.")


class Stage:
    """One frame."""

    def __init__(self, size, frame, steady=False):
        self.w, self.h = size
        self.tall = self.h > self.w
        self.frame, self.steady = frame, steady
        self.image = Image.new("RGB", size, BLACK)
        self.zoom, self.shift = 1.0, (0.0, 0.0)
        self.aim = (self.w / 2, self.h / 2)

    def fill(self, color):
        self.image.paste(color, (0, 0, self.w, self.h))

    def box(self, x0, y0, x1, y1):
        return x0 * self.w, y0 * self.h, x1 * self.w, y1 * self.h

    def pick(self, wide, tall):
        return self.box(*(tall if self.tall else wide))

    def ink(self, draw, color, soft=4.0, amount=60, level=0):
        """`draw` paints white on a mask. The edge gets soft and is then cut at a wobbling line, which moves 8 times a second."""
        mask = Image.new("L", self.image.size)
        draw(ImageDraw.Draw(mask))
        self.stamp(mask, color, soft, amount, level)

    def stamp(self, mask, color, soft=4.0, amount=60, level=0):
        found = mask.getbbox()
        if not found:
            return
        room = round(soft * 3) + 4
        area = (max(found[0] - room, 0), max(found[1] - room, 0), min(found[2] + room, self.w), min(found[3] + room, self.h))
        part = mask.crop(area).filter(ImageFilter.GaussianBlur(soft)) if soft else mask.crop(area)
        if amount:
            step = 0 if self.steady else self.frame // 7
            dx, dy = (step * 131) % 390, (step * 89) % 390
            wave = noise(self.image.size, amount).crop((area[0] + dx, area[1] + dy, area[2] + dx, area[3] + dy))
            part = ImageChops.add(part, wave, 1, -128 - level)
        elif level:
            part = part.point(lambda v: v + level)
        self.image.paste(color, area, part.point(SHARP[9 if soft > 2.5 else 5 if soft > 1.2 else 3]))

    def say(self, text, box, color, weight=1000, rough=60, align="l", most=150, turn=0.0):
        """Large type that fills the box."""
        x0, y0, x1, y1 = box
        f = fitted(text, round(x1 - x0), round(y1 - y0), weight, most)
        left, top, right, bottom = f.getbbox(text, anchor="ls")
        cap = f.getbbox("H", anchor="ls")
        x = x0 - left if align == "l" else (x0 + x1 - right - left) / 2
        y = (y0 + y1 - cap[1]) / 2
        soft = min(max((y1 - y0) / 90, 1.0), 4.0)
        if turn:
            mask = Image.new("L", self.image.size)
            ImageDraw.Draw(mask).text((x, y), text, 255, f, "ls")
            self.stamp(mask.rotate(turn, Image.BICUBIC, center=((x0 + x1) / 2, (y0 + y1) / 2)), color, soft, rough)
        else:
            self.ink(lambda d: d.text((x, y), text, 255, f, "ls"), color, soft, rough)

    def mono(self, text, x, y, size, color, anchor="ls", weight=700):
        self.image.paste(color, (0, 0), self._text(text, x, y, mono(size, weight), anchor))

    def _text(self, text, x, y, f, anchor):
        mask = Image.new("L", self.image.size)
        ImageDraw.Draw(mask).text((x, y), text, 255, f, anchor)
        return mask

    def round(self, box, radius, color, soft=2.6, amount=34):
        self.ink(lambda d: d.rounded_rectangle([round(v) for v in box], radius, 255), color, soft, amount)

    def clean(self, box, radius, color):
        """Without ink: for what belongs to the Mac."""
        self.ink(lambda d: d.rounded_rectangle([round(v) for v in box], radius, 255), color, 1.0, 0)

    def brush(self, points, color, width, amount=70):
        if len(points) < 2:
            return

        def draw(d):
            d.line(points, 255, round(width), "curve")
            for x, y in points[:: max(len(points) // 40, 1)] + [points[-1]]:
                d.ellipse([x - width / 2, y - width / 2, x + width / 2, y + width / 2], 255)
        self.ink(draw, color, 5, amount)

    def splash(self, x, y, size, age, color, seed=1, count=16):
        """Drops that fly away from a hit. `age` in beats."""
        if not 0 <= age < 0.9:
            return
        rnd = random.Random(seed)

        def draw(d):
            for _ in range(count):
                a, far, r = rnd.random() * math.tau, rnd.uniform(0.6, 1.5), rnd.uniform(0.02, 0.075)
                way = size * far * ease(age * 1.8)
                r = size * r * (1 - age / 0.9)
                px, py = x + math.cos(a) * way, y + math.sin(a) * way
                d.ellipse([px - r, py - r, px + r, py + r], 255)
        self.ink(draw, color, 3, 50)

    def finger(self, x, y, color=CREAM, size=None, press=0.0):
        r = (size or min(self.w, self.h) * 0.052) * (1 + 0.25 * press)
        w = r * (0.17 + 0.25 * press)
        self.ink(lambda d: (d.ellipse([x - r, y - r, x + r, y + r], 255), d.ellipse([x - r + w, y - r + w, x + r - w, y + r - w], 0),
                            d.ellipse([x - r * 0.32, y - r * 0.32, x + r * 0.32, y + r * 0.32], 255)), color, 1.2, 0)

    def ripple(self, x, y, age, color, size=0.5, width=16):
        if not 0 <= age < 1:
            return
        r = min(self.w, self.h) * size * ease(age)
        w = max(width * (1 - age), 1)
        self.ink(lambda d: d.ellipse([x - r, y - r, x + r, y + r], outline=255, width=round(w)), color, 1.5, 20)

    def icon(self, name, x, y, size, color, rough=45):
        s = size / 2

        def tri(d, cx, way, k=1.0):
            d.polygon([(cx - way * s * 0.5 * k, y - s * 0.8 * k), (cx + way * s * 0.72 * k, y), (cx - way * s * 0.5 * k, y + s * 0.8 * k)], 255)

        def draw(d):
            if name == "play":
                tri(d, x - s * 0.05, 1, 1.2)
            elif name == "pause":
                for k in (-1, 1):
                    d.rectangle([x + k * s * 0.42 - s * 0.24, y - s * 0.85, x + k * s * 0.42 + s * 0.24, y + s * 0.85], 255)
            elif name == "playpause":
                tri(d, x - s * 0.62, 1, 0.85)
                for k in (0, 1):
                    d.rectangle([x + s * (0.42 + k * 0.5), y - s * 0.66, x + s * (0.68 + k * 0.5), y + s * 0.66], 255)
            elif name in ("next", "previous"):
                way = 1 if name == "next" else -1
                tri(d, x - way * s * 0.5, way, 0.85)
                tri(d, x + way * s * 0.42, way, 0.85)
            elif name in ("speaker", "mute"):
                d.polygon([(x - s * 0.9, y - s * 0.3), (x - s * 0.5, y - s * 0.3), (x - s * 0.02, y - s * 0.75), (x - s * 0.02, y + s * 0.75), (x - s * 0.5, y + s * 0.3), (x - s * 0.9, y + s * 0.3)], 255)
                for r in (0.45, 0.85):
                    d.arc([x - r * s, y - r * s, x + r * s, y + r * s], -48, 48, 255, max(round(s * 0.16), 2))
                if name == "mute":
                    d.rectangle([x + s * 0.12, y - s, x + s * 1.2, y + s], 0)
                    for k in (-1, 1):
                        d.line([(x + s * 0.3, y - k * s * 0.36), (x + s * 1.0, y + k * s * 0.36)], 255, max(round(s * 0.2), 2))
            elif name == "sun":
                d.ellipse([x - s * 0.42, y - s * 0.42, x + s * 0.42, y + s * 0.42], 255)
                for i in range(8):
                    a = i * math.tau / 8
                    d.line([(x + math.cos(a) * s * 0.62, y + math.sin(a) * s * 0.62), (x + math.cos(a) * s * 0.95, y + math.sin(a) * s * 0.95)], 255, max(round(s * 0.17), 2))
        self.ink(draw, color, min(max(size / 90, 0.9), 3.5), rough if size > 60 else 0)

    def app(self, name, x, y, size):
        """An app's icon around (x, y)."""
        size = max(round(size), 8)
        icon = app_icon(name, size)
        self.image.paste(icon, (round(x - size / 2), round(y - size / 2)), icon)

    def pad(self, rect, zones, lit, border=LINE, grow=None):
        """The trackpad. `lit` gives how bright a zone is, from 0 to 1; one that is missing isn't there yet."""
        x0, y0, x1, y1 = rect
        w, h = x1 - x0, y1 - y0
        k = w / 1000
        self.clean((x0 - 4 * k, y0 - 4 * k, x1 + 4 * k, y1 + 4 * k), round(34 * k), border)
        self.clean(rect, round(30 * k), BODY)
        order = [z for z in zones if z[1] != "button"] + [z for z in zones if z[1] == "button"]
        for name, kind, zx, zy, zw, zh, sign in order:
            light = lit.get(name)
            if light is None:
                continue
            a, b = x0 + (zx * (w - 16 * k)) + 8 * k + 5 * k, y0 + (zy * (h - 16 * k)) + 8 * k + 5 * k
            c, e = x0 + ((zx + zw) * (w - 16 * k)) + 8 * k - 5 * k, y0 + ((zy + zh) * (h - 16 * k)) + 8 * k - 5 * k
            if kind == "button":
                self.round((a - 8 * k, b - 8 * k, c + 8 * k, e + 8 * k), round(20 * k), BODY, amount=0)
            base = DEEP if kind != "draw" else mix(BODY, DEEP, 0.55)
            self.round((a, b, c, e), round(16 * k), mix(base, RED, light))
            tone = mix(HOT, CREAM, 0.35 + light)
            # The top of a slider may lie below a button.
            top = b + (e - b) * 0.18 if kind == "slider" and zy == 0 and any(z[1] == "button" and z[2] < zx + zw and zx < z[2] + z[4] for z in zones) else b
            mx, my = (a + c) / 2, (top + e) / 2
            if sign in ("sun", "speaker", "previous", "next", "playpause"):
                self.icon(sign, mx, my, min(c - a, e - top) * (0.62 if kind == "slider" else 0.55), tone)
            elif sign and c - a > (e - top) * 0.42:
                room = (c - a) * 0.82
                high = min((e - top) * 0.42, room * 0.32)
                self.say(sign, (mx - room / 2, my - high / 2, mx + room / 2, my + high / 2), tone, align="m", most=110)
            elif sign:
                self.upright(sign, (a, top, c, e), tone)

    def upright(self, text, box, color, long=0.72, thick=0.5):
        """Type that stands on its side, for tall narrow zones."""
        w, h = round(box[2] - box[0]), round(box[3] - box[1])
        f = fitted(text, round(h * long), round(w * thick), 1000, 110)
        part = Image.new("L", (h, w))
        ImageDraw.Draw(part).text((h / 2, w / 2), text, 255, f, "mm")
        mask = Image.new("L", self.image.size)
        mask.paste(part.rotate(90, expand=True), (round(box[0]), round(box[1])))
        self.stamp(mask, color, 1.2 if w < 300 else 3, 30 if w < 300 else 55)

    def key(self, box, down, sign, name, word="", face_color=CREAM, ink_color=BLACK):
        """A key of the keyboard. `down` from 0 (up) to 1."""
        x0, y0, x1, y1 = box
        k = min(x1 - x0, y1 - y0)
        deep = k * 0.055
        y = deep * down
        self.clean((x0, y0 + deep, x1, y1 + deep), round(k * 0.1), mix(face_color, BLACK, 0.62))
        self.round((x0, y0 + y, x1, y1 + y), round(k * 0.1), face_color, 3, 30)
        if word:
            self.say(word, (x0 + k * 0.1, y0 + y + k * 0.12, x1 - k * 0.1, y1 + y - k * 0.32), ink_color)
            f = face(max(round(k * 0.15), 8), 100, 700)
            self.ink(lambda d: (d.text((x0 + k * 0.1, y1 + y - k * 0.09), name, 255, f, "ls"), d.text((x1 - k * 0.1, y1 + y - k * 0.09), sign, 255, f, "rs")), ink_color, 0.8, 0)
        else:
            self.say(sign, (x0 + k * 0.16, y0 + y + k * 0.2, x1 - k * 0.16, y1 + y - k * 0.34), ink_color, align="m", most=100)
            f = face(max(round(k * 0.11), 8), 100, 700)
            self.ink(lambda d: d.text(((x0 + x1) / 2, y1 + y - k * 0.12), name, 255, f, "ms"), ink_color, 0.8, 0)

    def window(self, box, title="", bar=True):
        x0, y0, x1, y1 = box
        k = min(self.w, self.h) / 1080
        self.clean(box, round(26 * k), CREAM)
        for i in range(3):
            cx, cy, r = x0 + (44 + i * 36) * k, y0 + 40 * k, 11 * k
            self.ink(lambda d: d.ellipse([cx - r, cy - r, cx + r, cy + r], 255), (214, 196, 190), 1, 0)
        if bar and x1 - x0 > 520 * k:
            self.clean((x0 + 190 * k, y0 + 17 * k, x1 - 60 * k, y0 + 63 * k), round(14 * k), (238, 222, 214))
            if title:
                self.mono(title, (x0 + x1 + 130 * k) / 2, y0 + 50 * k, round(28 * k), (130, 112, 108), "ms", 500)

    def mac_bar(self, icon, level):
        """The Mac's own level bar, top right."""
        k = min(self.w, self.h) / 1080
        x1, y0 = self.w - 36 * k, 34 * k
        x0, y1 = x1 - 330 * k, y0 + 62 * k
        self.clean((x0 - 2, y0 - 2, x1 + 2, y1 + 2), round(33 * k), (92, 84, 86))
        self.clean((x0, y0, x1, y1), round(31 * k), (38, 34, 36))
        self.icon(icon, x0 + 42 * k, (y0 + y1) / 2, 34 * k, CREAM, 0)
        a, b, m = x0 + 80 * k, x1 - 30 * k, (y0 + y1) / 2
        self.clean((a, m - 6 * k, b, m + 6 * k), round(6 * k), (96, 88, 90))
        self.clean((a, m - 6 * k, max(lerp(a, b, level), a + 12 * k), m + 6 * k), round(6 * k), (255, 255, 255))

    def arrow(self, x, y, size, down=0.0):
        """The mouse pointer."""
        k = size / 29 * (1 - 0.12 * down)
        points = [(x + a * k, y + b * k) for a, b in [(0, 0), (0, 25), (6, 19.5), (10, 29), (14.5, 27), (10.5, 18), (18, 18)]]
        self.ink(lambda d: d.line(points + points[:2], 255, round(3.4 * k), "curve"), (255, 255, 255), 1, 0)
        self.ink(lambda d: d.polygon(points, 255), (0, 0, 0), 1, 0)

    def done(self):
        image = self.image
        if self.zoom != 1 or self.shift != (0.0, 0.0):
            z = 1 / self.zoom
            ax, ay = self.aim
            image = image.transform(image.size, Image.AFFINE, (z, 0, ax - ax * z - self.shift[0] * z, 0, z, ay - ay * z - self.shift[1] * z), Image.BICUBIC)
            self.image = image
        k = min(self.w, self.h) / 1080
        # It isn't a recording, and says so on every frame.
        f = mono(round(22 * k), 600)
        d = ImageDraw.Draw(self.image)
        wide = f.getlength("ANIMATION")
        d.rounded_rectangle([self.w - wide - 34 * k, self.h - 42 * k, self.w - 10 * k, self.h - 10 * k], 6 * k, BLACK)
        d.text((self.w - 22 * k, self.h - 18 * k), "ANIMATION", GREY, f, "rs")
        return self.image

    def punch(self, age, by=0.05, shake=0.0):
        """A hit moves the camera. `age` in beats."""
        if age < 0 or self.steady:
            return
        fall = math.exp(-7 * age)
        self.zoom += by * fall
        self.shift = (self.shift[0] + shake * fall * math.sin(age * 60), self.shift[1] + shake * fall * math.cos(age * 47))


# Paths, as fractions of a box from -1 to 1

def circle(part, turns=1.03):
    return [(math.cos(-math.pi / 2 + turns * math.tau * part * i / 70), math.sin(-math.pi / 2 + turns * math.tau * part * i / 70)) for i in range(71)]


def along(corners, part):
    """The first `part` of a way through these corners."""
    legs = [math.dist(a, b) for a, b in zip(corners, corners[1:])]
    way, out = part * sum(legs), [corners[0]]
    for (a, b), leg in zip(zip(corners, corners[1:]), legs):
        t = min(way / leg, 1) if leg else 1
        for i in range(1, 9):
            out.append((lerp(a[0], b[0], t * i / 8), lerp(a[1], b[1], t * i / 8)))
        way -= leg
        if way <= 0:
            break
    return out


ZIGZAG = [(-1.0, 0.75), (-0.45, -0.75), (0.1, 0.75), (0.6, -0.75), (1.0, 0.6)]
SQUARE = [(-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1)]
STAR = [(math.sin(i * 4 * math.pi / 5), -math.cos(i * 4 * math.pi / 5)) for i in range(6)]
TRIANGLE = [(0, -0.9), (1, 0.85), (-1, 0.85), (0, -0.9)]


def place(points, x, y, rx, ry=None):
    return [(x + a * rx, y + b * (ry or rx)) for a, b in points]


# Scenes. Each gets the stage and the beats since it began.

def hold(s, b):
    if b < 1:
        # The key goes down on the very first frame, and ink runs out below it.
        far = lerp(0.36, 1.25, smooth(b * 1.05)) * max(s.w, s.h)
        x, y = s.w / 2, s.h / 2
        rnd = random.Random(3)
        blobs = [(rnd.random() * math.tau, rnd.uniform(0.72, 1.02), rnd.uniform(0.12, 0.3)) for _ in range(16)]

        def draw(d):
            d.ellipse([x - far * 0.72, y - far * 0.6, x + far * 0.72, y + far * 0.6], 255)
            for a, way, r in blobs:
                px, py, r = x + math.cos(a) * far * way * 0.8, y + math.sin(a) * far * way * 0.66, r * far * 0.8
                d.ellipse([px - r, py - r, px + r, py + r], 255)
        s.ink(draw, RED, 9, 80)
        grow = 1 + 0.10 * math.exp(-9 * b)
        a = s.pick((0.14, 0.1, 0.86, 0.86), (0.07, 0.2, 0.93, 0.76))
        cx, cy = (a[0] + a[2]) / 2, (a[1] + a[3]) / 2
        s.key((cx + (a[0] - cx) * grow, cy + (a[1] - cy) * grow, cx + (a[2] - cx) * grow, cy + (a[3] - cy) * grow), 1 if b > 0.06 else 0.5, KEY_SIGN, KEY_NAME, "HOLD")
        s.punch(b, 0.03, 14)
        return
    b -= 1
    order = ["brightness", "previous", "play", "next", "volume", "draw"]
    lit = {name: 0.35 + 0.65 * math.exp(-5 * (b - i * 0.125)) if b >= i * 0.125 else 0.0 for i, name in enumerate(order)}
    if s.tall:
        s.say("PAD", s.box(0.055, 0.05, 0.945, 0.24), CREAM)
        s.say("ON", s.box(0.055, 0.76, 0.945, 0.95), RED)
        wide = s.w * 0.93
        x, y = (s.w - wide) / 2, (s.h - wide / PAD_SHAPE) / 2
    else:
        wide = s.w * 0.86
        x, y = (s.w - wide) / 2, 32
    s.pad((x, y, x + wide, y + wide / PAD_SHAPE), PAD, lit)
    # Into the right edge, where the next scene goes on.
    push = smooth((b - 0.72) / 0.28)
    s.aim = (s.w * 0.94, s.h * 0.62)
    s.zoom = 1 + 1.6 * push**2
    s.punch(b, 0.05)


def level_at(b, low, high):
    """In steps of 2, as the default layout has it, with a pull on every quarter beat."""
    q = b * 4
    part = (math.floor(q) + ease((q % 1) * 1.6)) / 8
    return min(round(lerp(low, high, part) / 2) * 2, high)


def volume(s, b):
    v = level_at(b, 12, 84)
    y = s.h * (1 - v / 100)
    wave = [(x, y + 16 * math.sin(x / 130 + b * 9) + 8 * math.sin(x / 47 - b * 13)) for x in range(-40, s.w + 60, 20)]
    s.ink(lambda d: d.polygon(wave + [(s.w + 60, s.h + 60), (-40, s.h + 60)], 255), RED, 6, 80)
    s.say("VOLUME", s.pick((0.05, 0.09, 0.62, 0.27), (0.06, 0.12, 0.80, 0.25)), CREAM)
    s.say(str(v), s.pick((0.05, 0.36, 0.62, 0.9), (0.06, 0.32, 0.80, 0.9)), CREAM)
    fx = s.w * (0.86 if not s.tall else 0.895)
    for i in range(1, 20):
        ty = s.h * i / 20
        long = 34 if i % 2 else 60
        s.clean((s.w * 0.985 - long, ty - 3, s.w * 0.985, ty + 3), 2, CREAM if ty > y else LINE)
    s.finger(fx, min(max(y, s.h * 0.1), s.h * 0.92), press=0.4 * math.exp(-8 * (b * 4 % 1)))
    s.mac_bar("speaker", v / 100)
    s.punch(b * 4 % 1 / 4, 0.012)


def brightness(s, b):
    v = level_at(b, 6, 100)
    ground = mix(BLACK, CREAM, (v / 100) ** 1.2)
    ink = CREAM if v < 55 else BLACK
    s.fill(ground)
    x, y = (s.w * 0.58, s.h * 0.40) if not s.tall else (s.w * 0.56, s.h * 0.42)
    r = min(s.w, s.h) * lerp(0.07, 0.15, v / 100)

    def sun(d):
        d.ellipse([x - r, y - r, x + r, y + r], 255)
        for i in range(12):
            a = i * math.tau / 12 + b * 0.6
            one, two = r * 1.3, r * lerp(1.35, 2.2 if i % 2 else 1.9, v / 100)
            d.line([(x + math.cos(a) * one, y + math.sin(a) * one), (x + math.cos(a) * two, y + math.sin(a) * two)], 255, round(r * 0.2))
    s.ink(sun, RED, 5, 70)
    s.say("BRIGHTNESS", s.pick((0.16, 0.77, 0.95, 0.94), (0.17, 0.79, 0.95, 0.93)), ink)
    for i in range(1, 20):
        ty = s.h * i / 20
        long = 34 if i % 2 else 60
        s.clean((s.w * 0.015, ty - 3, s.w * 0.015 + long, ty + 3), 2, RED if ty > s.h * (1 - v / 100) else mix(ground, ink, 0.3))
    s.finger(s.w * (0.095 if not s.tall else 0.105), min(max(s.h * (1 - v / 100), s.h * 0.1), s.h * 0.92), ink, press=0.4 * math.exp(-8 * (b * 4 % 1)))
    s.mac_bar("sun", v / 100)
    s.punch(b * 4 % 1 / 4, 0.012)


def tap(s, b):
    names = ["previous", "play", "next"]
    if b >= 1:
        # Pause: the music stops too. Then play, and on the next beat everything is back.
        b -= 1
        if b < 0.75:
            s.fill(CREAM)
            s.icon("pause", s.w / 2, s.h / 2, min(s.w, s.h) * lerp(0.86, 0.80, ease(b * 3)), BLACK, 60)
            s.ripple(s.w / 2, s.h / 2, b / 0.75, RED, 0.62, 30)
            s.zoom = 1 + 0.02 * b
        else:
            s.fill(RED)
            age = b - 0.75
            s.icon("play", s.w / 2, s.h / 2, min(s.w, s.h) * lerp(0.7, 0.98, ease(age * 4)), CREAM, 60)
            s.finger(s.w / 2, s.h / 2, BLACK, press=1)
        return
    hit, age = (0, b) if b < 0.5 else (2, b - 0.5)
    s.fill(BLACK)
    gap = 14
    for i, name in enumerate(names):
        if s.tall:
            h = (s.h - 4 * gap) / 3
            box = (gap, gap + i * (h + gap), s.w - gap, gap + i * (h + gap) + h)
        else:
            w = (s.w - 4 * gap) / 3
            box = (gap + i * (w + gap), gap, gap + i * (w + gap) + w, s.h - gap)
        on = i == hit
        light = math.exp(-2.2 * age) if on else 0
        s.round(box, 34, mix(DEEP, RED, 0.25 + 0.75 * light) if on else mix(BODY, DEEP, 0.7), 4, 50)
        x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        size = min(box[2] - box[0], box[3] - box[1])
        jump = 1 + 0.32 * math.exp(-8 * age) if on else 0.86
        way = (-1 if i == 0 else 1) * 46 * math.exp(-6 * age) if on else 0
        s.icon("playpause" if name == "play" else name, x + way, y - (0 if s.tall else 60), size * 0.52 * jump, CREAM if on else HOT)
        if on:
            s.ripple(x, y + size * (0.0 if s.tall else 0.35), age * 1.7, CREAM, 0.3, 18)
            s.finger(x + (size * 0.75 if s.tall else 0), y + (0 if s.tall else size * 0.42), press=math.exp(-5 * age))
    if s.tall:
        s.say("TAP", s.box(0.06, 0.41, 0.3, 0.6), CREAM)
    else:
        s.say("TAP", s.box(0.37, 0.70, 0.63, 0.93), CREAM)
    s.punch(age, 0.03, 8)


def draw_circle(s, b):
    x, y = s.w / 2, s.h / 2
    r = min(s.w, s.h) * 0.39
    if b < 1:
        part = smooth(b / 0.92)
        way = place(circle(part), x, y, r)
        s.brush(way, RED, r * 0.24)
        s.say("DRAW", (x - r * 0.66, y - r * 0.3, x + r * 0.66, y + r * 0.3), CREAM, align="m")
        s.finger(*way[-1], size=r * 0.17)
        s.punch(b, 0.03)
        return
    b -= 1
    s.fill(RED)
    s.splash(x, y, max(s.w, s.h) * 0.5, b, BLACK, 5, 26)
    t = back(b * 3.4)
    goal = s.pick((0.05, 0.075, 0.95, 0.925), (0.045, 0.13, 0.955, 0.87))
    a = (x - r, y - r, x + r, y + r)
    s.window(tuple(lerp(p, q, t) for p, q in zip(a, goal)), "https://")
    if b > 0.1:
        g = goal
        w, h = g[2] - g[0], g[3] - g[1]
        roll = lerp(70, 0, ease((b - 0.1) * 2.4))
        s.say("SAFARI", (g[0] + w * 0.06, g[1] + h * 0.17 + roll, g[2] - w * 0.06, g[1] + h * 0.62 + roll), BLACK)
        for i, part in enumerate((0.94, 0.78, 0.86)):
            ly = g[1] + h * (0.70 + 0.085 * i) + roll * (1.6 + i)
            if ly < g[3] - 30:
                s.clean((g[0] + w * 0.06, ly, g[0] + w * 0.06 + w * 0.88 * part * ease((b - 0.1 - i * 0.06) * 2.5) + 20, min(ly + h * 0.04, g[3] - 14)), 10, (232, 214, 206))
        # Which shape did it.
        c = (g[2] - w * 0.09, g[1] + h * 0.84)
        s.brush(place(circle(1), *c, min(w, h) * 0.07), RED, min(w, h) * 0.026)
    s.punch(b, 0.05, 16)


def app_window(s, box, name, word, t, b, content):
    """An app that opens: `t` is how far it is, `box` where it comes from."""
    goal = s.pick((0.05, 0.075, 0.95, 0.925), (0.045, 0.13, 0.955, 0.87))
    g = tuple(lerp(p, q, t) for p, q in zip(box, goal))
    s.window(g, bar=False)
    w, h = g[2] - g[0], g[3] - g[1]
    if s.tall:
        size = min(w * 0.34, h * 0.3)
        s.app(name, g[0] + w * 0.08 + size / 2, g[1] + h * 0.10 + size / 2, size)
        s.say(word, (g[0] + w * 0.07, g[1] + h * 0.42, g[2] - w * 0.07, g[1] + h * 0.64), BLACK)
    else:
        size = h * 0.5
        s.app(name, g[0] + w * 0.05 + size / 2, g[1] + h * 0.13 + size / 2, size)
        s.say(word, (g[0] + w * 0.09 + size, g[1] + h * 0.18, g[2] - w * 0.06, g[1] + h * 0.58), BLACK)
    count = 26 if not s.tall else 16
    for i in range(count):
        part = w * 0.88 / count
        x, floor = g[0] + w * 0.06 + i * part, g[3] - h * 0.06
        if content == "music":
            high = h * 0.24 * abs(math.sin(i * 1.7 + b * 8)) * (0.6 + 0.4 * math.sin(i * 0.6)) + 14
            s.clean((x, floor - high, x + part * 0.66, floor), 4, RED)
        elif i % 4 == 0 and i + 4 <= count:
            # Photos, one after the other.
            k = max(back((b - 0.05 - i * 0.02) * 5), 0.02)
            s.round((x, floor - h * 0.2 * k, x + part * 3.7, floor), 10, [RED, BLACK, HOT, DEEP][i // 4 % 4], 2, 40)


def double_tap(s, b):
    if b < 1:
        s.fill(BLACK)
        for i in range(2):
            age = b - i * 0.5
            box = (0, i * s.h / 2, s.w, (i + 1) * s.h / 2) if s.tall else (i * s.w / 2, 0, (i + 1) * s.w / 2, s.h)
            if age < 0:
                continue
            s.ink(lambda d: d.rectangle([box[0] - (0 if i else 40), box[1] - (0 if i else 40), box[2] + 40 * i, box[3] + 40 * i], 255), RED if i == 0 else CREAM, 5, 80)
            ink = CREAM if i == 0 else BLACK
            w, h = box[2] - box[0], box[3] - box[1]
            s.say("TAP", (box[0] + w * 0.1, box[1] + h * (0.12 if s.tall else 0.14), box[2] - w * 0.1, box[1] + h * (0.66 if s.tall else 0.6)), ink, align="m", most=120)
            x, y = box[0] + w / 2, box[1] + h * 0.83
            s.ripple(x, y, age * 1.8, ink, 0.24, 18)
            s.finger(x, y, ink, press=math.exp(-6 * age))
            s.punch(age, 0.04, 14)
        return
    b -= 1
    s.fill(BLACK)
    big = 1 + 0.25 * math.exp(-8 * b)
    if s.tall:
        s.icon("mute", s.w * 0.47, s.h * 0.34, s.w * 0.7 * big, RED, 60)
        s.say("MUTE", s.box(0.07, 0.66, 0.93, 0.9), CREAM)
    else:
        s.icon("mute", s.w * 0.235, s.h * 0.5, s.h * 0.66 * big, RED, 60)
        s.say("MUTE", s.box(0.46, 0.24, 0.96, 0.76), CREAM)
    s.punch(b, 0.03, 10)


def press_hold(s, b):
    x, y = (s.w * 0.76, s.h * 0.5) if not s.tall else (s.w * 0.5, s.h * 0.68)
    r = min(s.w, s.h) * (0.33 if not s.tall else 0.32)
    if b < 1:
        s.fill(BLACK)
        if s.tall:
            s.say("PRESS", s.box(0.06, 0.06, 0.94, 0.21), CREAM)
            s.say("AND HOLD", s.box(0.06, 0.245, 0.94, 0.38), CREAM)
        else:
            s.say("PRESS", s.box(0.045, 0.12, 0.53, 0.47), CREAM)
            s.say("AND HOLD", s.box(0.045, 0.55, 0.53, 0.88), CREAM)
        s.ink(lambda d: d.ellipse([x - r, y - r, x + r, y + r], outline=255, width=round(r * 0.05)), LINE, 1.5, 20)
        s.brush(place(circle(max(b, 0.02), 1.0), x, y, r), RED, r * (0.16 + 0.10 * b))
        s.finger(x, y, CREAM, size=r * 0.42, press=b * 1.2)
        s.punch(b, 0.03)
        return
    b -= 1
    s.fill(RED)
    s.splash(x, y, max(s.w, s.h) * 0.5, b, BLACK, 41, 26)
    app_window(s, (x - r, y - r, x + r, y + r), "Music", "MUSIC", back(b * 4), b, "music")
    s.punch(b, 0.05, 16)


def key_slider(s, b):
    """The left edge of the ready-made pad for video: down is undo, up is redo."""
    down = b < 1
    part = b if down else 2 - b
    gone = min(math.floor(part * 8 + 0.001), 8) if down else max(math.ceil(part * 8 - 0.001), 0)
    ground, ink = (BLACK, CREAM) if down else (CREAM, BLACK)
    s.fill(ground)
    edge = s.w * (0.17 if not s.tall else 0.2)
    s.ink(lambda d: d.rectangle([-40, -40, edge, s.h + 40], 255), RED, 5, 70)
    for i in range(1, 9):
        ty = s.h * (0.06 + 0.11 * i)
        s.clean((edge - 54, ty - 4, edge - 18, ty + 4), 3, CREAM if i <= part * 8 else DEEP)
    hit = math.exp(-5 * (b * 8 % 1))
    s.finger(edge * 0.42, s.h * lerp(0.1, 0.92, part), CREAM, press=0.5 * hit)
    # A drawing of eight strokes, taken back one by one.
    cx, cy, rad = (s.w * 0.36, s.h * 0.49, s.h * 0.315) if not s.tall else (s.w * 0.6, s.h * 0.52, s.w * 0.27)
    strokes = [[STAR[i], STAR[i + 1]] for i in range(5)] + [[(-0.85, 1.12), (0.85, 1.12)], [(-0.85, 1.3), (0.5, 1.3)], [(0.62, -0.72), (0.86, -0.92)]]
    for line in strokes[: 8 - gone]:
        s.brush(place(along(line, 1), cx, cy - rad * 0.1, rad), RED, rad * 0.11)
    word, keys = ("UNDO", "⌘Z") if down else ("REDO", "⇧⌘Z")
    word_box = s.box(0.56, 0.16, 0.965, 0.6) if not s.tall else s.box(0.26, 0.05, 0.95, 0.24)
    key_box = s.box(0.56, 0.68, 0.80 if down else 0.88, 0.88) if not s.tall else s.box(0.26, 0.80, 0.66 if down else 0.80, 0.94)
    s.say(word, word_box, ink)
    s.round(key_box, 24, ink, 3, 50)
    w, h = key_box[2] - key_box[0], key_box[3] - key_box[1]
    s.say(keys, (key_box[0] + w * 0.12, key_box[1] + h * 0.24, key_box[2] - w * 0.12, key_box[3] - h * 0.24), mix(ground, RED, hit * 0.8), align="m")
    s.punch(b % 1, 0.025, 8)


def side_by_side(s, b):
    """The macro of the default layout: Safari on the left, Notes on the right."""
    x, y = s.w / 2, s.h / 2
    r = min(s.w, s.h) * 0.36
    if b < 1:
        s.fill(RED)
        way = place(along(SQUARE, smooth(b / 0.92)), x, y, r * (1.25 if not s.tall else 1), r)
        s.brush(way, CREAM, r * 0.24)
        s.say("1 SHAPE", (x - r * 0.8, y - r * 0.3, x + r * 0.8, y + r * 0.3), BLACK, align="m")
        s.finger(*way[-1], BLACK, size=r * 0.17)
        s.punch(b, 0.03)
        return
    b -= 1
    s.fill(BLACK)
    for i, (name, word) in enumerate((("Safari", "SAFARI"), ("Notes", "NOTES"))):
        age = b - i * 0.5
        if age < 0:
            continue
        goal = s.box(0.012 + i * 0.494, 0.02, 0.494 + i * 0.494, 0.80 if not s.tall else 0.84)
        dx = (1 - ease(age * 4.5)) * s.w * 0.55 * (-1 if i == 0 else 1)
        g = (goal[0] + dx, goal[1], goal[2] + dx, goal[3])
        s.window(g, bar=False)
        w, h = g[2] - g[0], g[3] - g[1]
        s.app(name, g[0] + w / 2, g[1] + h * (0.36 if not s.tall else 0.33), min(w * 0.55, h * 0.45))
        s.say(word, (g[0] + w * 0.1, g[1] + h * (0.66 if not s.tall else 0.6), g[2] - w * 0.1, g[1] + h * (0.90 if not s.tall else 0.78)), BLACK, align="m")
        s.punch(age, 0.035, 14)
    s.say("2 WINDOWS" if b >= 0.5 else "1 WINDOW", s.box(0.04, 0.85, 0.9, 0.955) if not s.tall else s.box(0.055, 0.87, 0.75, 0.96), HOT if b < 0.5 else CREAM, most=100)


STEPS = ["COPY", "NEW NOTE", "PASTE"]


def note(s, b):
    """The other macro: what is selected becomes a new note."""
    s.fill(RED)
    x, y = s.w / 2, s.h / 2
    r = min(s.w * 0.36, s.h * 0.38)
    way = place(along(TRIANGLE, smooth(b / 0.42)), x, y, r * 1.1, r)
    s.brush(way, CREAM, r * 0.26)
    if b < 0.5:
        s.finger(*way[-1], BLACK, size=r * 0.19)
        s.punch(b, 0.03)
        return
    looks = [(BLACK, CREAM), (CREAM, BLACK), (RED, CREAM)]
    for i, words in enumerate(STEPS):
        age = b - 0.5 - i * 0.5
        if age < 0:
            continue
        high = s.h / 3
        dx = (1 - back(age * 4.2)) * s.w * (1 if i % 2 == 0 else -1)
        ground, ink = looks[i]
        s.ink(lambda d: d.rectangle([dx - 90 if dx > 0 else dx - 60, high * i - 8 if i else -50, dx + s.w + 90, high * (i + 1) + (60 if i == 2 else 8)], 255), ground, 6, 90)
        m = s.w * 0.045
        s.say(str(i + 1), (dx + m, high * i + high * 0.2, dx + m + s.w * 0.07, high * (i + 1) - high * 0.2), RED if i < 2 else BLACK)
        s.say(words, (dx + m + s.w * (0.11 if not s.tall else 0.14), high * i + high * 0.18, dx + s.w - m, high * (i + 1) - high * 0.18), ink)
        s.punch(age, 0.025, 10)


def grid(across, down):
    return [(x / across, y / down, 1 / across, 1 / down) for y in range(down) for x in range(across)]


# Some of the places that a window can go to, in the order of the app's list.
PLACES = [(0, 0, .5, 1), (.25, 0, .5, 1), (.5, 0, .5, 1), (0, 0, 1, .5), (0, .5, 1, .5), *grid(2, 2), *grid(3, 1), (0, 0, 2 / 3, 1), (1 / 3, 0, 2 / 3, 1), *grid(4, 1), *grid(3, 2)]


def places(s, b):
    s.fill(BLACK)
    across, down = (6, 4) if not s.tall else (4, 6)
    gap = s.w * 0.014
    w, h = (s.w - gap * (across + 1)) / across, (s.h - gap * (down + 1)) / down
    for i, (px, py, pw, ph) in enumerate(PLACES):
        age = b - i // 6 * 0.25
        if age < 0:
            continue
        x, y = gap + i % across * (w + gap), gap + i // across * (h + gap)
        s.clean((x, y, x + w, y + h), 16, LINE)
        s.clean((x + 4, y + 4, x + w - 4, y + h - 4), 13, BODY)
        t = back(age * 5)
        a, c, e, f = lerp(0.25, px, t), lerp(0.25, py, t), lerp(0.75, px + pw, t), lerp(0.75, py + ph, t)
        inner = (x + 12 + a * (w - 24), y + 12 + c * (h - 24), x + 12 + e * (w - 24), y + 12 + f * (h - 24))
        s.round(inner, 8, mix(RED, CREAM, math.exp(-3.5 * age)), 2, 30)
    if b < 1:
        return
    for i, (words, ground) in enumerate((("47 WINDOW MOVES", CREAM), ("+ YOUR OWN", RED))):
        age = b - 1 - i * 0.5
        if age < 0:
            continue
        big = 1 + 0.5 * (1 - ease(age * 5))
        box = s.box(0.03, 0.30 + 0.21 * i, 0.97, 0.49 + 0.21 * i) if s.tall else s.box(0.06, 0.14 + 0.38 * i, 0.94 if i == 0 else 0.70, 0.49 + 0.38 * i)
        cx, cy, hw, hh = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, (box[2] - box[0]) / 2 * big, (box[3] - box[1]) / 2 * big
        s.round((cx - hw, cy - hh, cx + hw, cy + hh), 12, ground, 6, 95)
        s.say(words, (cx - hw * 0.93, cy - hh * 0.62, cx + hw * 0.93, cy + hh * 0.62), BLACK, align="m")
        s.punch(age, 0.035, 14)


@functools.lru_cache(None)
def ready_pads():
    """The pads as the app brings them."""
    out = []
    for name, title in (("windows", "WINDOWS"), ("browser", "BROWSER"), ("video", "VIDEO"), ("thirds", "THIRDS")):
        layer = next(iter(tomllib.loads((ROOT / f"docs/samples/pads/{name}.toml").read_text())["layer"].values()))
        signs = {"undo_redo": "UNDO / REDO", "play_pause": "playpause"}
        out.append((title, [(z, d["kind"], *d["rect"], signs.get(z, z.replace("_", " ").upper())) for z, d in layer["zone"].items()]))
    return out


def ready(s, b):
    at = min(int(b * 2), 3)
    age = b - at * 0.5
    title, zones = ready_pads()[at]
    s.fill(BLACK if at % 2 == 0 else RED)
    if s.tall:
        wide, x, y = s.w * 0.93, s.w * 0.035, (s.h - s.w * 0.93 / PAD_SHAPE) / 2
        s.say(title, s.box(0.055, 0.05, 0.945, 0.235), CREAM)
        s.say("READY-MADE", s.box(0.055, 0.775, 0.945, 0.92), CREAM if at % 2 else RED)
    else:
        wide, x, y = s.w * 0.665, s.w * 0.305, s.h * 0.04
        s.upright(title, s.box(0.01, 0.02, 0.29, 0.78), CREAM, 0.94, 0.62)
        s.say("READY-MADE PADS", s.box(0.03, 0.82, 0.90, 0.955), CREAM if at % 2 else RED)
    s.pad((x, y, x + wide, y + wide / PAD_SHAPE * (1 if s.tall else 0.94)), zones, {z[0]: 0.25 + 0.75 * math.exp(-4 * max(age - i * 0.02, 0)) for i, z in enumerate(zones)}, CREAM if at % 2 else LINE)
    s.punch(age, 0.03, 8)


def choose_app(s, b):
    """The app chooser: type, and the list gets shorter."""
    k = min(s.w, s.h) / 1080
    if b < 1:
        typed, rows = ("M", ["Music", "Mail", "Maps"]) if b < 0.5 else ("MA", ["Mail", "Maps"])
        s.fill(BLACK)
        field = s.pick((0.05, 0.06, 0.95, 0.33), (0.055, 0.05, 0.945, 0.24))
        s.round((field[0] - 5, field[1] - 5, field[2] + 5, field[3] + 5), 34 * k, HOT, 3, 30)
        s.round(field, 30 * k, BODY, 3, 30)
        high = field[3] - field[1]
        f = face(round(high * 0.86), 80, 1000)
        x, y = field[0] + 50 * k, field[3] - high * 0.2
        s.ink(lambda d: d.text((x, y), typed, 255, f, "ls"), CREAM, 2.5, 50)
        if (b * 4) % 1 < 0.6:
            s.clean((x + f.getlength(typed) + 14 * k, field[1] + high * 0.17, x + f.getlength(typed) + 32 * k, field[3] - high * 0.17), 3, HOT)
        step = s.h * (0.205 if not s.tall else 0.22)
        for i, name in enumerate(rows):
            top = field[3] + s.h * 0.035 + i * step
            box = (field[0], top, field[2], top + step * 0.9)
            s.round(box, 26 * k, RED if i == 0 else BODY, 3, 30)
            size = step * 0.7
            s.app(name, box[0] + 30 * k + size / 2, (box[1] + box[3]) / 2, size)
            w = (box[2] - box[0]) * (0.42 if not s.tall else 0.6)
            s.say(name.upper(), (box[0] + 70 * k + size, box[1] + step * 0.24, box[0] + 70 * k + size + w, box[3] - step * 0.24), CREAM, most=90)
        s.punch(b % 0.5, 0.02, 6)
        return
    b -= 1
    s.fill(RED)
    big = 1 + 0.35 * math.exp(-8 * b)
    x, y = (s.w * 0.25, s.h * 0.5) if not s.tall else (s.w * 0.5, s.h * 0.36)
    s.splash(x, y, max(s.w, s.h) * 0.45, b, BLACK, 51, 26)
    s.app("Maps", x, y, (s.h * 0.72 if not s.tall else s.w * 0.78) * big)
    s.say("MAPS", s.box(0.47, 0.27, 0.96, 0.73) if not s.tall else s.box(0.08, 0.70, 0.92, 0.91), CREAM)
    s.punch(b, 0.04, 14)


APPS = [("SAFARI", ["BACK", "REOPEN TAB", "NEW TAB"]), ("MAIL", ["REPLY", "ARCHIVE", "NEW MAIL"]), ("FINDER", ["TRASH", "NEW FOLDER", "DOWNLOADS"]), ("NOTES", ["BOLD", "NEW NOTE", "CHECKLIST"])]


def apps(s, b):
    at = min(int(b * 2), 3)
    age = b - at * 0.5
    name, buttons = APPS[at]
    ground, ink = [(RED, CREAM), (CREAM, BLACK), (BLACK, CREAM), (RED, BLACK)][at]
    s.fill(ground)
    k = min(s.w, s.h) / 1080
    slide = (1 - back(age * 5)) * s.w * 0.25
    s.mono("APP IN FRONT", s.w * 0.047, s.h * (0.115 if not s.tall else 0.09), round(44 * k), ink)
    g = s.pick((0.045, 0.17, 0.955, 0.58), (0.055, 0.13, 0.945, 0.47))
    size = (g[3] - g[1]) * (0.98 if not s.tall else 0.62)
    if s.tall:
        s.app(name.capitalize(), g[2] - size * 0.45 + slide, g[1] + size * 0.36, size * 0.9)
        s.say(name, (g[0] + slide, g[1] + (g[3] - g[1]) * 0.52, g[2] + slide, g[3] + s.h * 0.02), ink)
    else:
        s.app(name.capitalize(), g[0] + size / 2 + slide, (g[1] + g[3]) / 2, size)
        s.say(name, (g[0] + size + 50 * k + slide, g[1] + 20 * k, g[2] + slide, g[3] - 20 * k), ink)
    for i, words in enumerate(buttons):
        if s.tall:
            box = s.box(0.055, 0.525 + i * 0.145, 0.945, 0.525 + i * 0.145 + 0.128)
        else:
            box = s.box(0.045 + i * 0.306, 0.66, 0.045 + i * 0.306 + 0.297, 0.93)
        drop = 60 * (1 - back((age - i * 0.05) * 5))
        box = (box[0], box[1] + drop, box[2], box[3] + drop)
        s.round(box, round(26 * k), ink, 3, 40)
        w, h = box[2] - box[0], box[3] - box[1]
        s.say(words, (box[0] + w * 0.08, box[1] + h * 0.28, box[2] - w * 0.08, box[3] - h * 0.28), ground, align="m", most=88)
    s.punch(age, 0.03, 8)


def learn(s, b):
    s.fill(BLACK)
    k = min(s.w, s.h) / 1080
    s.say("TEACH IT YOUR SHAPE", s.pick((0.045, 0.07, 0.955, 0.21), (0.055, 0.045, 0.945, 0.15)), CREAM)
    starts = [0, 0.95, 1.85]
    longs = [0.85, 0.75, 0.65]
    for i in range(3):
        if s.tall:
            box = s.box(0.055, 0.19 + i * 0.262, 0.945, 0.19 + i * 0.262 + 0.245)
        else:
            box = s.box(0.045 + i * 0.307, 0.28, 0.045 + i * 0.307 + 0.296, 0.93)
        age = b - starts[i]
        on = 0 <= age < longs[i] + 0.1
        s.round((box[0] - 6, box[1] - 6, box[2] + 6, box[3] + 6), 34, RED if on else LINE, 3, 40)
        s.round(box, 30, BODY, 3, 40)
        w, h = box[2] - box[0], box[3] - box[1]
        f = face(round(h * 0.24), 60, 1000)
        s.ink(lambda d: d.text((box[0] + 26 * k, box[1] + 26 * k + h * 0.17), str(i + 1), 255, f, "ls"), HOT if age >= 0 else LINE, 1.5, 40)
        if age >= 0:
            r = min(w, h) * 0.37
            # Nobody draws the same star three times.
            tilt = [0.05, -0.09, 0.03][i]
            points = [(x * math.cos(tilt) - y * math.sin(tilt), x * math.sin(tilt) + y * math.cos(tilt)) for x, y in along(STAR, smooth(age / longs[i]))]
            way = place(points, (box[0] + box[2]) / 2 + (20 * k if not s.tall else 0), (box[1] + box[3]) / 2 + r * 0.08, r * (1, 0.94, 1.04)[i], r)
            s.brush(way, RED, r * 0.16)
            if on:
                s.finger(*way[-1], size=r * 0.17)
    s.punch(b % 1 if b < 3 else 9, 0.02)
    age = b - 2.75
    if age >= 0:
        big = 1 + 0.9 * (1 - ease(age * 5))
        cx, cy = s.w / 2, s.h * 0.56
        s.splash(cx, cy, s.w * 0.4, age, RED, 12, 24)
        hw, hh = s.w * 0.44 * big, (s.h * 0.17 if not s.tall else s.h * 0.1) * big
        mask = Image.new("L", s.image.size)
        ImageDraw.Draw(mask).rectangle([cx - hw, cy - hh, cx + hw, cy + hh], 255)
        s.stamp(mask.rotate(4, Image.BICUBIC, center=(cx, cy)), RED, 6, 95)
        s.say("LEARNED", (cx - hw * 0.93, cy - hh * 0.72, cx + hw * 0.93, cy + hh * 0.72), BLACK, align="m", turn=4)
        s.punch(age, 0.06, 22)


WIDTHS = [10, 25, 40]


def settings(s, b):
    """The settings window: type how wide a zone is, choose what it does, and the pad follows at once."""
    s.fill(CREAM)
    k = min(s.w, s.h) / 1080
    n = min(int(b * 2), 2)
    age = b - (n * 0.5 if b < 1.5 else 1.5)
    size = lerp(WIDTHS[max(n - 1, 0)], WIDTHS[n], back((b - n * 0.5) * 5)) / 100
    chosen = b >= 1.5
    word = "SCROLL" if chosen else "VOLUME"
    if s.tall:
        wide, x, y = s.w * 0.93, s.w * 0.035, s.h * 0.335
        s.say("MAKE IT", s.box(0.055, 0.045, 0.945, 0.17), RED, most=110)
        s.say("YOURS", s.box(0.055, 0.825, 0.945, 0.95), RED, most=130)
        first, second = s.box(0.035, 0.205, 0.485, 0.31), s.box(0.515, 0.205, 0.965, 0.31)
    else:
        wide, x, y = s.w * 0.60, s.w * 0.365, s.h * 0.05
        s.say("MAKE IT YOURS", s.box(0.035, 0.78, 0.965, 0.93), RED)
        first, second = s.box(0.035, 0.05, 0.335, 0.42), s.box(0.035, 0.45, 0.335, 0.70)
    zones = [("mine", "slider", 0, 0, size, 1, word if size > 0.16 else "speaker"), ("draw", "draw", 0.42, 0, 0.58, 1, "DRAW HERE")]
    s.pad((x, y, x + wide, y + wide / PAD_SHAPE * (1 if s.tall else 0.99)), zones, {"mine": 0.55 + 0.45 * math.exp(-4 * age), "draw": 0.0}, BLACK)
    # The field with the number.
    s.round(first, 28 * k, BLACK if not chosen else (240, 224, 216), 2, 24)
    a, t, c, e = first
    w, h = c - a, e - t
    ink = BLACK if chosen else CREAM
    if s.tall:
        room = (a + w * 0.12, t + h * 0.22, c - w * 0.2, e - h * 0.22)
    else:
        s.mono("WIDTH", a + 36 * k, t + 72 * k, round(48 * k), ink)
        room = (a + w * 0.07, t + h * 0.36, c - w * 0.16, e - h * 0.12)
    s.say(f"{WIDTHS[n]}%", room, ink, most=78)
    if not chosen and (b * 4) % 1 < 0.6:
        s.clean((c - w * 0.12, room[1] - 6 * k, c - w * 0.12 + 12 * k, room[3] + 6 * k), 3, HOT)
    # The choice below it.
    s.round(second, 28 * k, RED if chosen else (240, 224, 216), 2, 24)
    a, t, c, e = second
    s.say(word, (a + (c - a) * 0.09, t + (e - t) * 0.27, c - (c - a) * 0.09, e - (e - t) * 0.27), CREAM if chosen else BLACK, align="m", most=80)
    if not s.tall:
        x, y, w = c - 44 * k, t + 40 * k, 13 * k
        s.ink(lambda d: d.line([(x - w, y - w / 2), (x, y + w / 2), (x + w, y - w / 2)], 255, round(7 * k), "curve"), CREAM if chosen else BLACK, 0.8, 0)
    move = smooth((b - 1.05) / 0.4)
    if b > 1:
        s.arrow(lerp(s.w * 0.5, a + (c - a) * 0.76, move), lerp(s.h * 0.95, t + (e - t) * 0.62, move), 100 * k, math.exp(-7 * age) if chosen else 0)
    s.punch(age, 0.025, 8)


CODE = [
    f'pad.layer("{KEY_CODE}") {{ my =>',
    '    my.draw_area(',
    '        rect(0.0, 0.0, 1.0, 1.0))',
    '    my.shape("zigzag") { ctx =>',
    '        ctx.open_app("Photos")',
    '    }',
    '}',
]


def code(s, b):
    s.fill(BLACK)
    k = min(s.w, s.h) / 1080
    size = round(s.w * (0.0375 if not s.tall else 0.0455))
    f = mono(size, 640)
    x, y, step = s.w * (0.05 if not s.tall else 0.045), s.h * (0.27 if not s.tall else 0.215), size * (1.42 if not s.tall else 1.75)
    s.round((x - 8 * k, s.h * 0.055, x + 470 * k, s.h * 0.055 + 84 * k), 10, RED, 4, 80)
    s.mono("config.blood", x + 24 * k, s.h * 0.055 + 59 * k, round(54 * k), BLACK)
    total = sum(len(line.strip()) for line in CODE)
    # Typed in bursts, one on every quarter beat.
    q = b * 4
    typed = total * min((math.floor(q) + ease((q % 1) * 2)) / 7, 1)
    colors = {'"': (255, 230, 163)}
    left = typed
    caret = (x, y)
    for i, line in enumerate(CODE):
        body = line.strip()
        show = max(min(round(left), len(body)), 0)
        left -= len(body)
        px = x + f.getlength(line[: len(line) - len(body)])
        inside = False
        run, tone = "", CREAM

        def put(run, tone, px):
            if run:
                s.mono(run, px, y + i * step, size, tone, weight=640)
            return px + f.getlength(run)
        for ch in body[:show]:
            want = colors['"'] if ch == '"' or inside else GREY if ch in "(){}=>,." else CREAM
            if ch == '"':
                inside = not inside
            if want != tone:
                px, run, tone = put(run, tone, px), "", want
            run += ch
        px = put(run, tone, px)
        if show:
            caret = (px, y + i * step)
    if b < 2 or (b * 2) % 1 < 0.5:
        s.clean((caret[0] + 4, caret[1] - size * 0.82, caret[0] + 4 + size * 0.5, caret[1] + size * 0.18), 2, HOT)
    age = b - 2
    if age >= 0 and b < 3:
        g = s.pick((0.50, 0.70, 0.955, 0.925), (0.055, 0.72, 0.945, 0.94))
        big = 1 + 0.6 * (1 - ease(age * 6))
        cx, cy, hw, hh = (g[0] + g[2]) / 2, (g[1] + g[3]) / 2, (g[2] - g[0]) / 2 * big, (g[3] - g[1]) / 2 * big
        s.round((cx - hw, cy - hh, cx + hw, cy + hh), 12, RED, 6, 95)
        s.say("SAVED", (cx - hw * 0.9, cy - hh * 0.66, cx + hw * 0.9, cy + hh * 0.66), BLACK, align="m")
        s.punch(age, 0.05, 16)
    # Right away: draw it, and it happens.
    age = b - 2.5
    if age >= 0:
        s.fill(RED)
        r = min(s.w, s.h) * 0.36
        x, y = s.w / 2, s.h * 0.5
        way = place(along(ZIGZAG, smooth(age / 0.45)), x, y, r * 1.1, r * 0.75)
        if b < 3:
            s.brush(way, CREAM, r * 0.2)
            s.finger(*way[-1], BLACK)
        else:
            age = b - 3
            s.splash(x, y, s.w * 0.5, age, BLACK, 21, 26)
            app_window(s, (x - r, y - r, x + r, y + r), "Photos", "PHOTOS", back(age * 4), age, "photos")
            s.punch(age, 0.05, 16)


def let_go(s, b):
    if b < 1:
        # The first scene the other way round: the key comes up, and the ink runs back.
        far = lerp(1.25, 0.0, smooth(b * 1.05)) * max(s.w, s.h)
        x, y = s.w / 2, s.h / 2
        s.ink(lambda d: d.ellipse([x - far * 0.72, y - far * 0.6, x + far * 0.72, y + far * 0.6], 255), RED, 9, 95)
        jump = 26 * math.exp(-7 * b)
        a = s.pick((0.14, 0.1, 0.86, 0.86), (0.07, 0.2, 0.93, 0.76))
        s.key((a[0], a[1] - jump, a[2], a[3] - jump), max(1 - b * 14, 0), KEY_SIGN, KEY_NAME, "LET GO")
        s.punch(b, 0.03, 8)
        return
    b -= 1
    s.fill(BLACK)
    if s.tall:
        wide, x, y = s.w * 0.93, s.w * 0.035, (s.h - s.w * 0.93 / PAD_SHAPE) / 2
        s.say("JUST A", s.box(0.055, 0.06, 0.945, 0.23), CREAM)
        s.say("TRACKPAD", s.box(0.055, 0.77, 0.945, 0.94), CREAM)
    else:
        wide, x, y = s.w * 0.86, s.w * 0.07, 32
    high = wide / PAD_SHAPE
    s.pad((x, y, x + wide, y + high), [], {})
    if not s.tall:
        s.say("JUST A TRACKPAD", (x + 70, y + 60, x + wide - 70, y + 330), CREAM)
    t = smooth(b * 1.15)
    fx, fy = lerp(x + wide * 0.2, x + wide * 0.62, t), y + high * (0.72 - 0.22 * math.sin(t * math.pi))
    s.finger(fx, fy)
    s.arrow(fx + 130, fy - 90, 110)
    s.zoom = 1 + 0.03 * b


def logo_mask(size, x, y, k, wide=72):
    """The drop of icon.svg around (x, y)."""
    mask = Image.new("L", size)
    d = ImageDraw.Draw(mask)
    points = [drop_point(i / 160) for i in range(161)]
    points = [(x + (a - 512) * k, y + (c - 502) * k) for a, c in points]
    d.line(points, 255, round(wide * k), "curve")
    r = wide * k / 2
    for px, py in points:
        d.ellipse([px - r, py - r, px + r, py + r], 255)
    return mask


def word_mask(size, x, y, k):
    """The letters of header.py: circles and stems, drawn here as lines."""
    big = 2
    mask = Image.new("L", (size[0] * big, size[1] * big))
    d = ImageDraw.Draw(mask)
    w, r0 = 27 * k * big, 54

    def line(a, b, c, e):
        p = [((x + a * k) * big, (y + b * k) * big), ((x + c * k) * big, (y + e * k) * big)]
        d.line(p, 255, round(w))
        for px, py in p:
            d.ellipse([px - w / 2, py - w / 2, px + w / 2, py + w / 2], 255)

    def ring(cx):
        r = (r0 * k) * big + w / 2
        px, py = (x + cx * k) * big, (y - r0 * k) * big
        d.ellipse([px - r, py - r, px + r, py + r], outline=255, width=round(w))

    def bowl(at, top, radius, straight):
        r = radius * k * big + w / 2
        cx, cy = (x + (at + straight) * k) * big, (y + (top + radius) * k) * big
        d.arc([cx - r, cy - r, cx + r, cy + r], -90, 90, 255, round(w))
        line(at, top, at + straight, top)
        line(at, top + 2 * radius, at + straight, top + 2 * radius)
    paths, wide = letters()
    for name, (_, at) in zip("Bloodpad", paths):
        if name == "B":
            line(at, 0, at, -170)
            bowl(at, -170, 39, 40)
            bowl(at, -92, 46, 48)
        elif name == "l":
            line(at, 0, at, -170)
        else:
            ring(at + r0)
            if name == "d":
                line(at + 108, 0, at + 108, -170)
            elif name == "a":
                line(at + 108, 0, at + 108, -108)
            elif name == "p":
                line(at, -108, at, 62)
    return mask.resize(size, Image.LANCZOS)


def logo(s, b):
    s.fill(BLACK)
    k = min(s.w, s.h) / 1080
    if s.tall:
        x, y, size = s.w / 2, s.h * 0.33, 0.86
        wx, wy, wk = s.w * 0.10, s.h * 0.72, s.w * 0.80 / 1078
    else:
        x, y, size = s.w * 0.215, s.h * 0.44, 0.92
        wx, wy, wk = s.w * 0.385, s.h * 0.535, s.w * 0.55 / 1078
    # The heart goes on beating.
    beat = math.exp(-6 * (b % 1)) + 0.6 * math.exp(-8 * ((b - 0.25) % 1))
    size *= 1 + 0.035 * beat * (b > 0.9)
    age = min(b / 0.75, 1)
    soft = lerp(95, 3, ease(age)) * k
    s.stamp(logo_mask(s.image.size, x, y, size * k, lerp(190, 72, ease(age))), RED, max(soft, 3), 95 if age < 1 else 45, round(lerp(46, 0, ease(age))))
    s.splash(x, y, 520 * k, b, RED, 31, 34)
    dot = back((b - 0.5) * 4)
    if b > 0.5:
        r = 74 * size * k * max(dot, 0)
        px, py = x + (388 - 512) * size * k, y + (434 - 502) * size * k
        s.ink(lambda d: d.ellipse([px - r, py - r, px + r, py + r], 255), CREAM, 1.5, 20)
    if b >= 1:
        part = ease((b - 1) * 2.4)
        mask = word_mask(s.image.size, wx, wy, wk)
        cut = Image.new("L", mask.size)
        ImageDraw.Draw(cut).rectangle([0, 0, wx - 40 + (1078 * wk + 80) * part, s.h], 255)
        s.stamp(ImageChops.multiply(mask, cut), CREAM, 1.6, 30)
    small = round((44 if not s.tall else 46) * k)
    if b >= 1.75:
        words = "FOR YOUR MAC’S TRACKPAD"
        shown = words[: math.ceil(len(words) * ease((b - 1.75) * 2.2))]
        s.mono(shown, wx - 8 * k, wy + (0.145 if not s.tall else 0.105) * s.h, small, CREAM)
    if b >= 2.5:
        words, f = "WRITTEN IN BLOOD", mono(small, 700)
        wide = f.getlength(words)
        big = 1 + 0.5 * (1 - ease((b - 2.5) * 6))
        x0, y1 = wx - 8 * k, wy + (0.245 if not s.tall else 0.175) * s.h
        s.round((x0 - 4 * k, y1 - small * 1.12 * big, x0 + (wide + 36 * k) * big, y1 + small * 0.42), 6, RED, 3.5, 85)
        s.mono(words, x0 + 16 * k, y1, small, BLACK)
        s.punch(b - 2.5, 0.02, 8)
    s.punch(b, 0.06, 20)


SCENES = [
    (0, hold), (2, volume), (4, brightness), (6, tap), (8, double_tap), (10, press_hold), (12, key_slider), (14, draw_circle), (16, side_by_side),
    (18, note), (20, places), (22, ready), (24, choose_app), (26, apps), (28, learn), (32, settings), (34, code), (38, let_go), (40, logo),
]


def render(size, frame, steady=False):
    s = Stage(size, frame, steady)
    start, scene = [x for x in SCENES if x[0] * BEAT <= frame][-1]
    scene(s, frame / BEAT - start)
    return s.done()


def save(job):
    size, frame, path, steady = job
    render(size, frame, steady).save(path, compress_level=1)


def picture(job):
    size, frame = job
    return render(size, frame).resize((size[0] // 4, size[1] // 4), Image.LANCZOS)


def main():
    args = sys.argv[1:]
    if len(args) not in (2, 4) or args[0] not in SIZES:
        sys.exit(__doc__)
    size, out = SIZES[args[0]], pathlib.Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    total = BEATS * BEAT
    with multiprocessing.Pool(min(int(os.environ.get("JOBS", "6")), multiprocessing.cpu_count())) as pool:
        if len(args) == 4 and args[2] == "--sheet":
            frames = list(range(0, total, FPS // 2))
            cells = pool.map(picture, [(size, f) for f in frames], chunksize=1)
            across = 6 if size[0] > size[1] else 9
            w, h = cells[0].size
            sheet = Image.new("RGB", (across * (w + 8) + 8, math.ceil(len(cells) / across) * (h + 34) + 8), (70, 70, 70))
            for i, cell in enumerate(cells):
                x, y = 8 + i % across * (w + 8), 34 + i // across * (h + 34)
                sheet.paste(cell, (x, y))
                ImageDraw.Draw(sheet).text((x, y - 6), f"{frames[i] / FPS:.1f} s  beat {frames[i] / BEAT:.1f}", (255, 255, 255), mono(18, 500), "ls")
            sheet.save(args[3])
        elif len(args) == 4 and args[2] == "--at":
            pool.map(save, [(size, round(float(b) * BEAT), out / f"{args[0]}-{b}.png", False) for b in args[3].split(",")], chunksize=1)
        else:
            every = 4 if args[0] == "gif" else 1
            pool.map(save, [(size, f, out / f"frame-{f // every + 1:04}.png", every > 1) for f in range(0, total, every)], chunksize=4)


if __name__ == "__main__":
    main()
