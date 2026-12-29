"""Tkinter-free artwork helpers shared by the Qt studio and cover cache.

The Tk theme in aero.py imports this module's ideas for the older client, but
the packaged Qt app must not import aero.py or tkinter.
"""
import colorsys
import functools
import hashlib
import math
import pathlib
import random
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ACCENT = "#ff3d6e"
AERO = "#4cc9ff"


def rgb(value):
    if isinstance(value, tuple):
        return value[:3]
    value = str(value).lstrip("#")
    if len(value) == 3:
        value = "".join(c * 2 for c in value)
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    t = max(0.0, min(1.0, float(t)))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _art_dir():
    base = getattr(sys, "_MEIPASS", None) or pathlib.Path(__file__).resolve().parent
    return pathlib.Path(base) / "artwork"


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")


def _glow_field(w, h, blobs, base):
    sw, sh = 160, 100
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    xx /= sw
    yy /= sh
    out = np.zeros((sh, sw, 3), np.float32) + np.array(rgb(base), np.float32)
    for cx, cy, r, color, strength in blobs:
        d = ((xx - cx) * 1.5) ** 2 + (yy - cy) ** 2
        k = (np.exp(-d / (r * r)) * strength)[..., None]
        out = out + (np.array(rgb(color), np.float32) - out) * k
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    return img.resize((max(1, w), max(1, h)), Image.BICUBIC)


@functools.lru_cache(maxsize=64)
def generated_cover(seed):
    h = int(hashlib.sha1(str(seed).encode()).hexdigest()[:8], 16)
    rnd = random.Random(h)
    hue = (h % 360) / 360

    def col(dh, s, v):
        return tuple(int(c * 255) for c in colorsys.hsv_to_rgb((hue + dh) % 1, s, v))

    img = _glow_field(360, 360, [
        (0.2, 0.15, 0.7, col(0, .75, .95), 1.0),
        (0.85, 0.7, 0.6, col(0.14, .8, .8), 0.9),
        (0.4, 1.0, 0.5, col(-0.1, .8, .5), 0.8)], col(0.05, .7, .25)).convert("RGBA")
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    style = rnd.randrange(3)
    if style == 0:
        for i in range(6):
            r = 40 + i * 26
            draw.ellipse((180 - r, 180 - r, 180 + r, 180 + r), outline=(255, 255, 255, 90 - i * 12), width=3)
    elif style == 1:
        for i in range(17):
            a = 20 + rnd.random() * 90 * math.sin((i + 1) / 18 * math.pi)
            x = 62 + i * 14
            draw.rounded_rectangle((x, 180 - a, x + 7, 180 + a), 3, fill=(255, 255, 255, 150))
    else:
        for i in range(5):
            pts = [(x, 150 + i * 22 + 30 * math.sin(x / 50 + i)) for x in range(0, 361, 10)]
            draw.line(pts, fill=(255, 255, 255, 110), width=4)
    img.alpha_composite(layer)
    return img.convert("RGB")


@functools.lru_cache(maxsize=32)
def _bundled(slug):
    path = _art_dir() / (slug + ".jpg")
    if slug and path.is_file():
        try:
            with Image.open(path) as im:
                return im.convert("RGB")
        except OSError:
            return None
    return None


def cover_for(artist=None, fallback="unbound"):
    artist = artist or {}
    for key in (artist.get("slug"), _slug(artist.get("name"))):
        key = _slug(key)
        img = _bundled(key)
        if img is not None:
            return img
    return generated_cover(artist.get("name") or fallback)


def rounded(img, size, r):
    w, h = (size, size) if isinstance(size, int) else size
    w, h = max(2, int(w)), max(2, int(h))
    out = ImageOps.fit(img.convert("RGB"), (w, h), Image.LANCZOS).convert("RGBA")
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), min(r, w // 2, h // 2), fill=255)
    out.putalpha(mask)
    return out


def dominant(img):
    small = np.asarray(img.convert("RGB").resize((24, 24)), np.float32).reshape(-1, 3)
    sat = small.max(1) - small.min(1)
    weight = (sat + 8) ** 2
    c = (small * weight[:, None]).sum(0) / weight.sum()
    hh, s, v = colorsys.rgb_to_hsv(*(c / 255))
    return tuple(int(x * 255) for x in colorsys.hsv_to_rgb(hh, max(s, .55), max(v, .8)))


def palette_from_cover(img):
    if img is None:
        return (255, 61, 110), (76, 201, 255), (12, 14, 24)
    primary = dominant(img)
    secondary = mix(primary, (76, 201, 255), 0.45)
    wash = mix(primary, (8, 10, 18), 0.72)
    return primary, secondary, wash
