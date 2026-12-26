#!/usr/bin/env python3
"""Makes the sound of the film, out of nothing but numbers: no samples and no other files.

    beat.py OUT.wav

The scenes of film.py say when something happens, so the sound moves along when a scene does. Needs numpy.
"""
import sys
import wave

import numpy as np

from film import BEAT, BEATS, FPS, SCENES

RATE = 48000
LONG = BEAT / FPS  # one beat in seconds
TOTAL = round(BEATS * LONG * RATE)
rng = np.random.default_rng(5)

# Notes of the bass, one for each pair of beats: F, F, A flat, E flat.
BASS = [43.65, 43.65, 51.91, 38.89]


def span(seconds):
    return np.arange(round(seconds * RATE)) / RATE


def swept(high, low, fall, t):
    """A sine that drops from `high` to `low`."""
    return np.sin(2 * np.pi * (low * t + (high - low) * (1 - np.exp(-fall * t)) / fall))


def soften(x, cut):
    """Takes away what is above `cut` Hz."""
    freq = np.fft.rfftfreq(len(x), 1 / RATE)
    return np.fft.irfft(np.fft.rfft(x) / (1 + (freq / cut) ** 4), len(x))


def kick():
    t = span(0.36)
    return np.tanh(2.2 * swept(190, 46, 34, t) * np.exp(-8.5 * t)) + 0.25 * rng.standard_normal(len(t)) * np.exp(-400 * t)


def clap():
    t = span(0.24)
    noise = rng.standard_normal(len(t))
    noise -= soften(noise, 1100)
    shape = sum(np.where(t >= d, np.exp(-(t - d) * f), 0) for d, f in ((0, 180), (0.011, 180), (0.023, 24)))
    return 0.42 * noise * shape


def hat(long=0.05):
    t = span(long)
    noise = rng.standard_normal(len(t))
    return (noise - soften(noise, 7000)) * np.exp(-t * 5 / long) * 0.3


def tick(tone=2100):
    """The small tap of the trackpad."""
    t = span(0.03)
    return np.sin(2 * np.pi * tone * t) * np.exp(-190 * t) + 0.7 * np.sin(2 * np.pi * 230 * t) * np.exp(-120 * t)


def stab(root, long=0.5, steps=(0, 3, 7, 12)):
    """A short chord: the hit when a shape is understood."""
    t = span(long)
    out = np.zeros(len(t))
    for step in steps:
        f = root * 2 ** (step / 12)
        for off in (0.995, 1.0, 1.006):
            out += 2 * ((f * off * t) % 1) - 1
    return soften(out, 2600) * np.exp(-6.5 * t) * np.minimum(t * 400, 1) / 9


def thud():
    """The key, all the way down."""
    t = span(0.8)
    return np.tanh(1.8 * swept(120, 34, 12, t)) * np.exp(-4.2 * t) + 0.5 * soften(rng.standard_normal(len(t)), 900) * np.exp(-26 * t)


def swish(long, up=True):
    """A finger that draws: noise that opens."""
    t = span(long)
    noise = rng.standard_normal(len(t))
    part = t / long if up else 1 - t / long
    low, high = soften(noise, 900), soften(noise, 6000)
    return (low * (1 - part) + (high - low) * part) * np.sin(np.pi * np.clip(t / long, 0, 1)) ** 0.7 * 0.5


class Track:
    def __init__(self):
        self.sum = np.zeros((TOTAL, 2))
        self.duck = np.ones(TOTAL)

    def put(self, beat, sound, loud=1.0, side=0.0):
        at = round(beat * LONG * RATE)
        part = sound[: max(TOTAL - at, 0)]
        self.sum[at:at + len(part), 0] += part * loud * (1 - max(side, 0))
        self.sum[at:at + len(part), 1] += part * loud * (1 + min(side, 0))


def make():
    at = {scene.__name__: start for start, scene in SCENES}
    drums, tune = Track(), Track()
    # Pause is pressed, and later mute: silence.
    pauses = [(at[name] + 1, at[name] + 1.75) for name in ("tap", "double_tap")]
    end = at["let_go"]

    def quiet(beat):
        return any(a <= beat < b for a, b in pauses) or beat >= end

    for beat in range(BEATS):
        if not quiet(beat):
            drums.put(beat, kick(), 0.95)
            hit = round(beat * LONG * RATE)
            fall = np.minimum(np.arange(round(0.26 * RATE)) / (0.26 * RATE) + 0.18, 1)
            part = drums.duck[hit:hit + len(fall)]
            part[:] = np.minimum(part, fall[: len(part)])
            if beat % 2 and beat > 1:
                drums.put(beat, clap(), 0.75)
        for i in range(4):
            q = beat + i / 4
            if not quiet(q) and q >= 1:
                drums.put(q, hat(0.11 if i == 2 else 0.035), 0.55 if i == 2 else 0.26, 0.25 if i % 2 else -0.25)
    # Bass between the kicks.
    for half in range(2, end * 2):
        beat = half / 2
        for add in ((0, 0.25) if half % 2 else (0.25,)):
            q = beat + add
            if quiet(q):
                continue
            f = BASS[int(q // 2) % 4] * (2 if half % 8 == 7 else 1)
            t = span(0.25 * LONG * 1.05)
            saw = sum(np.sin(2 * np.pi * f * n * t) / n for n in range(1, 9))
            tune.put(q, np.tanh(1.5 * saw * np.exp(-3 * t)) * np.minimum(np.minimum(t * 300, (t[-1] - t) * 300), 1), 0.40)

    drums.put(0, thud(), 1.0)
    for i in range(6):
        tune.put(at["hold"] + 1 + i * 0.125, tick(700 * 2 ** (i / 6)), 0.5, -0.5 + i * 0.2)
    # A tick at every step of the sliders, higher and higher.
    for name, side in (("volume", 0.35), ("brightness", -0.35)):
        for i in range(16):
            tune.put(at[name] + i / 8, tick(1300 * 2 ** (i / 12)), 0.3 + 0.02 * i, side)
    for add, f in ((0, 174.6), (0.5, 233.1), (1, 87.3), (1.75, 349.2)):
        tune.put(at["tap"] + add, tick(1700), 0.7)
        tune.put(at["tap"] + add, stab(f, 0.3), 0.5)
    # A line while the finger draws, a hit when the shape is there.
    for start, long, hit, root in (
        (at["draw_circle"], 1, 1, 174.6), (at["side_by_side"], 1, 1, 207.7), (at["note"], 0.45, 0.5, 174.6), (at["code"] + 2.5, 0.45, 0.5, 174.6),
        (at["learn"], 0.85, None, 0), (at["learn"] + 0.95, 0.75, None, 0), (at["learn"] + 1.85, 0.65, None, 0),
    ):
        tune.put(start, swish(long * LONG), 0.5)
        if hit:
            tune.put(start + hit, stab(root), 0.95)
    for i, step in enumerate((3, 5)):
        tune.put(at["note"] + 1 + i * 0.5, stab(174.6 * 2 ** (step / 12)), 0.8, 0.3 - 0.6 * i)
    # Two windows: one from the left, one from the right.
    for i in range(2):
        tune.put(at["side_by_side"] + 1 + i * 0.5, swish(0.2), 0.6, 0.7 * (2 * i - 1))
        drums.put(at["side_by_side"] + 1 + i * 0.5, thud(), 0.5)
    tune.put(at["side_by_side"] + 1.5, stab(261.6), 0.9)
    for name in ("ready", "apps"):
        for i in range(4):
            beat = at[name] + i * 0.5
            tune.put(beat, stab((174.6, 207.7, 155.6, 233.1)[i], 0.24), 0.55, (-0.3, 0.3)[i % 2])
            tune.put(beat, tick(900), 0.6)
    for i in range(2):
        tune.put(at["double_tap"] + i * 0.5, tick(1700), 0.9, 0.5 * (2 * i - 1))
        tune.put(at["double_tap"] + i * 0.5, stab((174.6, 233.1)[i], 0.2), 0.7, 0.4 * (2 * i - 1))
    # Press and hold: it winds up, and then it opens.
    for i in range(8):
        tune.put(at["press_hold"] + i / 8, tick(500 * 2 ** (i / 4)), 0.25 + 0.05 * i)
    tune.put(at["press_hold"], swish(LONG), 0.5)
    drums.put(at["press_hold"] + 1, thud(), 0.9)
    tune.put(at["press_hold"] + 1, stab(233.1), 0.95)
    # Undo goes down the scale, redo up again.
    for i in range(16):
        tune.put(at["key_slider"] + i / 8, tick(1400 * 2 ** (-(i if i < 8 else 15 - i) / 6)), 0.5, -0.4)
    for i in range(4):
        tune.put(at["places"] + i * 0.25, stab(174.6 * 2 ** ((0, 3, 7, 12)[i] / 12), 0.16), 0.5, (-0.4, 0.4)[i % 2])
    for i in range(2):
        drums.put(at["places"] + 1 + i * 0.5, thud(), 0.7)
        tune.put(at["places"] + 1 + i * 0.5, stab((174.6, 233.1)[i]), 0.8)
        tune.put(at["choose_app"] + i * 0.5, tick(1200 + 300 * i), 0.9)
    drums.put(at["choose_app"] + 1, thud(), 0.9)
    tune.put(at["choose_app"] + 1, stab(207.7), 0.95)
    drums.put(at["learn"] + 2.75, thud(), 0.6)
    tune.put(at["learn"] + 2.75, stab(174.6, 0.7, (0, 7, 12, 15)), 1.0)
    for i in range(4):
        tune.put(at["settings"] + i * 0.5, tick(1500 + 250 * i), 0.8)
        tune.put(at["settings"] + i * 0.5, stab(174.6 * 2 ** ((0, 3, 5, 7)[i] / 12), 0.22), 0.5)
    for i in range(28):
        tune.put(at["code"] + i / 16, tick(rng.uniform(900, 1500)), 0.34, rng.uniform(-0.4, 0.4))
    tune.put(at["code"] + 2, stab(233.1, 0.3), 0.8)
    # Let go: only the key, then a breath, then the drop.
    drums.put(end, thud(), 0.55)
    tune.put(end, tick(420), 0.9)
    tune.put(end + 0.9, swish(1.1 * LONG), 0.75)
    last = at["logo"]
    drums.put(last, thud(), 1.0)
    tune.put(last, stab(87.3, 1.6, (0, 7, 12, 15, 19, 24)), 1.0)
    for beat in range(1, 4):
        # The heart: two beats close together.
        drums.put(last + beat, kick(), 0.8)
        drums.put(last + beat + 0.25, kick(), 0.45)
    tune.put(last + 1, stab(174.6, 0.9, (0, 7, 12)), 0.45)
    tune.put(last + 2.5, stab(349.2, 0.6, (0, 7)), 0.5)

    mix = drums.sum * 0.8 + tune.sum * drums.duck[:, None] * 0.75
    mix = np.tanh(mix)
    mix *= 0.84 / np.abs(mix).max()
    fade = round(0.03 * RATE)
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return mix


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with wave.open(sys.argv[1], "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes((make() * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    main()
