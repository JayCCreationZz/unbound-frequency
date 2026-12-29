"""Aero glass theme for Unbound Frequency HQ.

Tkinter cannot blur what sits behind a widget, so the frosted glass, gloss and
glow are rendered with Pillow/numpy into canvas backdrops. On Windows the
native frame is themed through DWM (ctypes); every call fails soft.
"""
import colorsys
import ctypes
import functools
import hashlib
import math
import pathlib
import random
import re
import sys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps, ImageTk

# Palette -----------------------------------------------------------------
BASE = "#0b0d16"
SURFACE = "#151826"      # flat interior of widget pages
CARD = "#1d2133"
FIELD = "#10131f"
LINE = "#323a55"
TEXT = "#f5f7ff"
DIM = "#aab3cc"
FAINT = "#7d87a3"
ACCENT = "#ff3d6e"       # Apple Music style pink-red
ACCENT_SOFT = "#ff8fab"
AERO = "#4cc9ff"         # Aero sky blue
GOOD = "#7ee0b0"
SELECT = "#5a2340"

FONT = "Segoe UI"
FONT_SEMI = "Segoe UI"
MONO = "Consolas"
_fonts_ready = False


def init_fonts(root):
    global FONT, FONT_SEMI, MONO, _fonts_ready
    try:
        families = set(tkfont.families(root))
    except tk.TclError:
        return
    for name in ("Segoe UI", "Selawik", "Open Sans", "Noto Sans", "DejaVu Sans"):
        if name in families:
            FONT = name
            break
    semi = FONT + " Semibold"
    FONT_SEMI = semi if semi in families else FONT
    for name in ("Consolas", "Cascadia Mono", "DejaVu Sans Mono", "Liberation Mono"):
        if name in families:
            MONO = name
            break
    _fonts_ready = True


def font(size=10, weight="normal"):
    if weight == "semi":
        return (FONT_SEMI, size) if FONT_SEMI != FONT else (FONT, size, "bold")
    return (FONT, size, "bold" if weight in (True, "bold") else "normal")


def rgb(value):
    if isinstance(value, tuple):
        return value[:3]
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(c * 2 for c in value)
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def hexc(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v))) for v in c[:3])


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# Text polish -------------------------------------------------------------
_KEEP = {"HQ": "HQ", "WAV": "WAV", "QA": "QA", "EP": "EP", "UF": "UF",
         "DISTROKID": "DistroKid", "FORMSPREE": "Formspree", "CSV": "CSV"}
_SPECIAL = {
    "OPEN DISTROKID MY MUSIC": "Open DistroKid My Music",
    "ENTER THE MANAGEMENT HALL": "Sign in",
    "OPEN WEB MANAGEMENT HALL": "Open web Management Hall",
    "OPEN MANAGEMENT HALL": "Management Hall",
    "QUICK SWITCH  Ctrl+K": "Quick switch",
    "DISTROKID RELEASE PREPARATION": "DistroKid release preparation",
    "ALBUM ARTWORK QUALITY CONTROL": "Artwork quality control",
}


def nice(text):
    """Turn SHOUTED labels into calmer sentence case for display."""
    raw = str(text)
    core = re.sub(r"^[↑♫▣✓→↻＋+\s]+", "", raw)
    core = re.sub(r"[\s→]+$", "", core)
    if core in _SPECIAL:
        return _SPECIAL[core]
    letters = [c for c in core if c.isalpha()]
    if not letters or any(c.islower() for c in letters):
        return core if core else raw
    words = []
    for i, word in enumerate(core.split()):
        if word in _KEEP:
            words.append(_KEEP[word])
        else:
            words.append(word.capitalize() if i == 0 else word.lower())
    return " ".join(words)


# Artwork -----------------------------------------------------------------
def _art_dir():
    base = getattr(sys, "_MEIPASS", None) or pathlib.Path(__file__).resolve().parent
    return pathlib.Path(base) / "artwork"


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")


def _gradient(w, h, top, bottom):
    t = np.linspace(0, 1, max(1, h), dtype=np.float32)[:, None, None]
    a, b = np.array(rgb(top), np.float32), np.array(rgb(bottom), np.float32)
    col = (a + (b - a) * t).astype(np.uint8)
    return Image.fromarray(np.repeat(col, max(1, w), axis=1), "RGB")


def _glow_field(w, h, blobs, base):
    """Soft radial colour field, computed small and upscaled."""
    sw, sh = 160, 100
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    xx /= sw
    yy /= sh
    out = np.zeros((sh, sw, 3), np.float32) + np.array(rgb(base), np.float32)
    for cx, cy, r, color, strength in blobs:
        d = ((xx - cx) * 1.5) ** 2 + (yy - cy) ** 2
        k = (np.exp(-d / (r * r)) * strength)[..., None]
        out = out + (np.array(rgb(color), np.float32) - out) * k
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")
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
    d = ImageDraw.Draw(layer)
    style = rnd.randrange(3)
    if style == 0:
        for i in range(6):
            r = 40 + i * 26
            d.ellipse((180 - r, 180 - r, 180 + r, 180 + r), outline=(255, 255, 255, 90 - i * 12), width=3)
    elif style == 1:
        for i in range(17):
            a = 20 + rnd.random() * 90 * math.sin((i + 1) / 18 * math.pi)
            x = 62 + i * 14
            d.rounded_rectangle((x, 180 - a, x + 7, 180 + a), 3, fill=(255, 255, 255, 150))
    else:
        for i in range(5):
            pts = [(x, 150 + i * 22 + 30 * math.sin(x / 50 + i)) for x in range(0, 361, 10)]
            d.line(pts, fill=(255, 255, 255, 110), width=4)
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
    """Public roster artwork when the artist is known, else a generated cover."""
    artist = artist or {}
    for key in (artist.get("slug"), _slug(artist.get("name"))):
        key = _slug(key)
        img = _bundled(key)
        if img is not None:
            return img
    return generated_cover(artist.get("name") or fallback)


def _nine(w, h, r, draw):
    """Build a large rounded shape from a small supersampled tile."""
    c = int(r) + 3
    t = c * 2 + 2
    tile = draw(t, t, r)
    out = Image.new("L", (w, h), tile.getpixel((c, c)))
    mid_w, mid_h = w - 2 * c, h - 2 * c
    out.paste(tile.crop((c, 0, c + 1, c)).resize((mid_w, c), Image.NEAREST), (c, 0))
    out.paste(tile.crop((c, t - c, c + 1, t)).resize((mid_w, c), Image.NEAREST), (c, h - c))
    out.paste(tile.crop((0, c, c, c + 1)).resize((c, mid_h), Image.NEAREST), (0, c))
    out.paste(tile.crop((t - c, c, t, c + 1)).resize((c, mid_h), Image.NEAREST), (w - c, c))
    for sx, dx in ((0, 0), (t - c, w - c)):
        for sy, dy in ((0, 0), (t - c, h - c)):
            out.paste(tile.crop((sx, sy, sx + c, sy + c)), (dx, dy))
    return out


@functools.lru_cache(maxsize=128)
def round_mask(w, h, r):
    if w * h > 40000 and min(w, h) > 2 * r + 10:
        return _nine(w, h, r, round_mask)
    s = 3
    m = Image.new("L", (w * s, h * s), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * s - 1, h * s - 1), r * s, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def rounded(img, size, r):
    w, h = (size, size) if isinstance(size, int) else size
    w, h = max(2, int(w)), max(2, int(h))
    out = ImageOps.fit(img.convert("RGB"), (w, h), Image.LANCZOS).convert("RGBA")
    out.putalpha(round_mask(w, h, min(r, w // 2, h // 2)))
    return out


def dominant(img):
    small = np.asarray(img.convert("RGB").resize((24, 24)), np.float32).reshape(-1, 3)
    sat = small.max(1) - small.min(1)
    weight = (sat + 8) ** 2
    c = (small * weight[:, None]).sum(0) / weight.sum()
    hh, s, v = colorsys.rgb_to_hsv(*(c / 255))
    return tuple(int(x * 255) for x in colorsys.hsv_to_rgb(hh, max(s, .55), max(v, .8)))


def backdrop(w, h, art=None):
    """Blurred, artwork-tinted wallpaper with an Aero light sweep."""
    w, h = max(8, w), max(8, h)
    aurora = _glow_field(320, 200, [
        (0.05, 0.0, 0.75, "#1f7fd6", 0.95),
        (0.95, 0.1, 0.7, "#d92a6a", 0.9),
        (0.55, 1.05, 0.7, "#5b3fd0", 0.85),
        (0.1, 1.0, 0.5, "#14a3b8", 0.6)], "#0a0d1c")
    if art is not None:
        blur = ImageOps.fit(art.convert("RGB"), (160, 100)).filter(ImageFilter.GaussianBlur(9))
        blur = ImageEnhance.Color(blur).enhance(1.9)
        blur = ImageEnhance.Brightness(blur).enhance(1.5).resize((320, 200), Image.BICUBIC)
        tint = dominant(art)
        field = _glow_field(320, 200, [(0.7, 0.15, 0.9, tint, 0.85)], "#0a0d1c")
        aurora = Image.blend(aurora, Image.blend(blur, field, 0.45), 0.62)
    aurora = Image.blend(aurora, Image.new("RGB", aurora.size, (8, 10, 20)), 0.28)
    img = aurora.resize((w, h), Image.BICUBIC).convert("RGBA")
    # Diagonal Aero reflections.
    sweep = Image.new("L", (w // 4 + 1, h // 4 + 1), 0)
    d = ImageDraw.Draw(sweep)
    sw, sh = sweep.size
    for x0, width, a in ((0.18, 0.10, 26), (0.33, 0.03, 18), (0.62, 0.14, 16), (0.8, 0.025, 14)):
        x = x0 * sw
        d.polygon([(x, 0), (x + width * sw, 0), (x + width * sw - sh * .6, sh), (x - sh * .6, sh)], fill=a)
    sweep = sweep.filter(ImageFilter.GaussianBlur(2)).resize((w, h), Image.BILINEAR)
    white = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    white.putalpha(sweep)
    img.alpha_composite(white)
    return img


def _alpha_grad(w, h, stops):
    ys = np.linspace(0, 1, h)
    col = np.interp(ys, [s[0] for s in stops], [s[1] for s in stops]).astype(np.uint8)[:, None]
    return Image.fromarray(np.repeat(col, w, axis=1), "L")


def _masked(color_img, mask):
    out = color_img.convert("RGBA")
    out.putalpha(mask)
    return out


def _mul(a, b):
    from PIL import ImageChops
    return ImageChops.multiply(a, b)


@functools.lru_cache(maxsize=128)
def _ring(w, h, r, width=1.0):
    if w * h > 40000 and min(w, h) > 2 * r + 10:
        return _nine(w, h, r, lambda a, b, c: _ring(a, b, c, width))
    s = 3
    m = Image.new("L", (w * s, h * s), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * s - 1, h * s - 1), r * s, outline=255, width=int(width * s))
    return m.resize((w, h), Image.LANCZOS)


def shadow(canvas, box, r=16, spread=10, alpha=110, color=(0, 0, 0), dy=5):
    x0, y0, x1, y1 = [int(v) for v in box]
    pad = spread * 2
    w, h = x1 - x0 + pad * 2, y1 - y0 + pad * 2
    if w <= 0 or h <= 0:
        return
    k = 4
    m = Image.new("L", (max(1, w // k), max(1, h // k)), 0)
    ImageDraw.Draw(m).rounded_rectangle((pad // k, pad // k, (w - pad) // k, (h - pad) // k), max(1, r // k), fill=alpha)
    m = m.filter(ImageFilter.GaussianBlur(spread / k)).resize((w, h), Image.BILINEAR)
    paste(canvas, _masked(Image.new("RGB", (w, h), rgb(color)), m), x0 - pad, y0 - pad + dy)


def paste(canvas, img, x, y):
    x, y = int(x), int(y)
    cx, cy = max(0, -x), max(0, -y)
    if cx or cy:
        img = img.crop((cx, cy, img.width, img.height))
    if x + cx >= canvas.width or y + cy >= canvas.height:
        return
    canvas.alpha_composite(img, (x + cx, y + cy))


def glass(canvas, box, r=18, tint=(14, 17, 30), opacity=150, gloss=34, edge=95,
          flat=None, drop=True):
    """Frosted glass pane composited over the backdrop."""
    x0, y0, x1, y1 = [int(v) for v in box]
    w, h = x1 - x0, y1 - y0
    if w < 4 or h < 4:
        return
    r = min(r, w // 2, h // 2)
    if drop:
        shadow(canvas, box, r)
    mask = round_mask(w, h, r)
    if flat is not None:
        fill = Image.new("RGB", (w, h), rgb(flat))
        paste(canvas, _masked(fill, mask), x0, y0)
    else:
        fill = Image.new("RGB", (w, h), rgb(tint))
        paste(canvas, _masked(fill, mask.point(lambda v: v * opacity // 255)), x0, y0)
    if gloss:
        g = min(0.5, 90 / h) if h > 110 else 0.5
        tail = gloss * 0.3 if h <= 110 else 0
        sheen = _alpha_grad(w, h, [(0, gloss), (g, tail), (min(1, g + 0.01), 0), (1, 0)])
        paste(canvas, _masked(Image.new("RGB", (w, h), (255, 255, 255)), _mul(mask, sheen)), x0, y0)
    if edge:
        fade = _alpha_grad(w, h, [(0, edge), (0.5, edge * 0.35), (1, edge * 0.5)])
        paste(canvas, _masked(Image.new("RGB", (w, h), (255, 255, 255)), _mul(_ring(w, h, r), fade)), x0, y0)


BUTTONS = {
    # top, bottom, text
    "primary": ("#ff6f93", "#e01f55", "#ffffff"),
    "secondary": ("#3a4260", "#262c44", "#f2f5ff"),
    "ghost": ("#262b40", "#1b1f31", "#c9d1e8"),
    "danger": ("#8a2c45", "#5c1a2e", "#ffe6ec"),
    "aero": ("#5ccfff", "#1b7fd8", "#ffffff"),
}


@functools.lru_cache(maxsize=256)
def pill(w, h, variant="secondary", state="normal", r=None):
    """Glossy Aero button sprite (RGBA)."""
    w, h = max(6, int(w)), max(6, int(h))
    top, bottom, _ = BUTTONS.get(variant, BUTTONS["primary"])
    if state == "hover":
        top, bottom = mix(top, "#ffffff", .16), mix(bottom, "#7fd8ff" if variant in ("secondary", "ghost") else "#ffffff", .22)
    elif state == "down":
        top, bottom = mix(top, "#000000", .15), mix(bottom, "#000000", .15)
    elif state == "disabled":
        top, bottom = "#262a3a", "#20232f"
    r = h // 2 if r is None else min(r, h // 2)
    mask = round_mask(w, h, r)
    img = _masked(_gradient(w, h, top, bottom), mask)
    if state != "disabled":
        sheen = _alpha_grad(w, h, [(0, 80), (0.48, 22), (0.52, 0), (1, 0)])
        img.alpha_composite(_masked(Image.new("RGB", (w, h), (255, 255, 255)), _mul(mask, sheen)))
        glow = _alpha_grad(w, h, [(0, 0), (0.6, 0), (1, 70 if state == "hover" else 40)])
        gcol = (120, 220, 255) if variant in ("secondary", "ghost", "aero") else (255, 170, 190)
        img.alpha_composite(_masked(Image.new("RGB", (w, h), gcol), _mul(mask, glow)))
    fade = _alpha_grad(w, h, [(0, 150 if state != "disabled" else 40), (1, 50 if state != "disabled" else 20)])
    img.alpha_composite(_masked(Image.new("RGB", (w, h), (255, 255, 255)), _mul(_ring(w, h, r), fade)))
    return img


# Icons -------------------------------------------------------------------
@functools.lru_cache(maxsize=256)
def icon(name, size=18, color="#ffffff"):
    """Small line icons drawn on a 24-unit grid."""
    S = 96
    k = S / 24
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = rgb(color) + (255,)
    lw = int(2 * k)

    def P(*pts):
        return [(x * k, y * k) for x, y in pts]

    def L(*pts):
        d.line(P(*pts), fill=c, width=lw, joint="curve")
        for x, y in (pts[0], pts[-1]):
            d.ellipse((x * k - lw / 2, y * k - lw / 2, x * k + lw / 2, y * k + lw / 2), fill=c)

    def R(a, b, e, f, r=2, fill=False):
        d.rounded_rectangle((a * k, b * k, e * k, f * k), r * k, fill=c if fill else None, outline=c, width=lw)

    def O(x, y, r, fill=False):
        d.ellipse(((x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k), fill=c if fill else None, outline=c, width=lw)

    def A(box, a, b):
        d.arc(tuple(v * k for v in box), a, b, fill=c, width=lw)

    def G(*pts):
        d.polygon(P(*pts), fill=c)

    if name == "home":
        L((3, 11), (12, 3), (21, 11)); L((5, 10), (5, 21), (19, 21), (19, 10)); L((10, 21), (10, 15), (14, 15), (14, 21))
    elif name == "upload":
        L((12, 16), (12, 4)); L((7, 9), (12, 4), (17, 9)); L((4, 15), (4, 20), (20, 20), (20, 15))
    elif name == "music":
        L((9, 18), (9, 5), (20, 3), (20, 16)); O(6.5, 18, 2.8, True); O(17.5, 16, 2.8, True)
    elif name == "artist":
        O(12, 8, 4); A((4, 14, 20, 30), 190, 350)
    elif name == "disc":
        O(12, 12, 9.5); O(12, 12, 2.8)
    elif name == "inbox":
        L((3, 13), (6, 5), (18, 5), (21, 13), (21, 19), (3, 19), (3, 13), (8, 13), (10, 16), (14, 16), (16, 13), (21, 13))
    elif name == "tasks":
        R(4, 4, 20, 20, 3); L((8, 12), (11, 15), (16, 9))
    elif name == "send":
        L((21, 3), (3, 10), (10, 14), (14, 21), (21, 3)); L((10, 14), (21, 3))
    elif name == "image":
        R(3, 4, 21, 20, 3); O(9, 9.5, 1.8, True); L((4, 18), (10, 13), (13, 16), (16, 12), (20, 16))
    elif name == "wave":
        for x, a in ((4, 2), (8, 6), (12, 9), (16, 5), (20, 3)):
            L((x, 12 - a), (x, 12 + a))
    elif name == "sync":
        A((4, 4, 20, 20), 200, 340); A((4, 4, 20, 20), 20, 160)
        L((20, 4), (20, 9), (15, 9)); L((4, 20), (4, 15), (9, 15))
    elif name == "search":
        O(10.5, 10.5, 6.5); L((15.5, 15.5), (20, 20))
    elif name == "logout":
        L((10, 4), (4, 4), (4, 20), (10, 20)); L((9, 12), (20, 12)); L((16, 8), (20, 12), (16, 16))
    elif name == "download":
        L((12, 4), (12, 15)); L((7, 10), (12, 15), (17, 10)); L((5, 20), (19, 20))
    elif name == "menu":
        for y in (6, 12, 18):
            L((4, y), (20, y))
    elif name == "play":
        G((7, 4), (20, 12), (7, 20))
    elif name == "pause":
        R(6, 4, 10, 20, 1, True); R(14, 4, 18, 20, 1, True)
    elif name == "next":
        G((5, 5), (16, 12), (5, 19)); R(16, 5, 19, 19, 1, True)
    elif name == "prev":
        G((19, 5), (8, 12), (19, 19)); R(5, 5, 8, 19, 1, True)
    elif name == "stop":
        R(6, 6, 18, 18, 2, True)
    elif name == "close":
        L((6, 6), (18, 18)); L((18, 6), (6, 18))
    elif name == "volume":
        G((3, 9), (7, 9), (12, 5), (12, 19), (7, 15), (3, 15)); A((9, 8, 17, 16), -50, 50); A((9, 4, 21, 20), -50, 50)
    elif name == "expand":
        L((14, 4), (20, 4), (20, 10)); L((20, 4), (13, 11)); L((10, 20), (4, 20), (4, 14)); L((4, 20), (11, 13))
    elif name == "left":
        L((15, 5), (8, 12), (15, 19))
    elif name == "right":
        L((9, 5), (16, 12), (9, 19))
    elif name == "plus":
        L((12, 5), (12, 19)); L((5, 12), (19, 12))
    elif name == "link":
        L((14, 4), (20, 4), (20, 10)); L((20, 4), (11, 13)); L((18, 14), (18, 20), (4, 20), (4, 6), (10, 6))
    else:
        O(12, 12, 6, True)
    return im.resize((size, size), Image.LANCZOS)


# Widgets -----------------------------------------------------------------
class GlassButton(tk.Canvas):
    """Glossy pill button with the subset of tk.Button's API the app uses."""

    def __init__(self, parent, text, command, variant="primary", height=34, padx=16, size=10):
        self._bg = parent.cget("bg")
        self._text = nice(text)
        self._command = command
        self._variant = variant if variant in BUTTONS else "primary"
        self._state = "normal"
        self._hover = self._down = self._focus = False
        self._font = tkfont.Font(root=parent, font=font(size, "semi"))
        self._padx = padx
        self._img = None
        self._min_w = 0
        super().__init__(parent, width=self._natural(), height=height, bg=self._bg,
                         highlightthickness=0, bd=0, cursor="hand2", takefocus=1)
        self.bind("<Configure>", lambda e: self._paint())
        self.bind("<Enter>", lambda e: self._set(_hover=True))
        self.bind("<Leave>", lambda e: self._set(_hover=False, _down=False))
        self.bind("<ButtonPress-1>", lambda e: self._set(_down=True))
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<FocusIn>", lambda e: self._set(_focus=True))
        self.bind("<FocusOut>", lambda e: self._set(_focus=False))
        self.bind("<Return>", lambda e: self.invoke())
        self.bind("<space>", lambda e: self.invoke())

    def _natural(self):
        return self._font.measure(self._text) + self._padx * 2

    def _set(self, **kw):
        self.__dict__.update(kw)
        self._paint()

    def _release(self, e):
        was = self._down
        self._set(_down=False)
        if was and 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height():
            self.invoke()

    def invoke(self):
        if self._state != "disabled" and self._command:
            return self._command()

    def _paint(self):
        if not self.winfo_exists():
            return
        w, h = self.winfo_width(), self.winfo_height()
        if w < 8 or h < 8:
            return
        state = ("disabled" if self._state == "disabled" else
                 "down" if self._down else "hover" if (self._hover or self._focus) else "normal")
        base = Image.new("RGBA", (w, h), rgb(self._bg) + (255,))
        base.alpha_composite(pill(w - 2, h - 2, self._variant, state), (1, 1))
        if self._focus:
            ImageDraw.Draw(base).rounded_rectangle((0, 0, w - 1, h - 1), h // 2, outline=rgb(AERO) + (255,))
        self._img = ImageTk.PhotoImage(base.convert("RGB"), master=self)
        self.delete("all")
        self.create_image(0, 0, image=self._img, anchor="nw")
        fg = FAINT if state == "disabled" else BUTTONS[self._variant][2]
        self.create_text(w / 2, h / 2, text=self._text, fill=fg, font=self._font)

    def configure(self, cnf=None, **kw):
        if cnf:
            kw = dict(cnf, **kw)
        repaint = False
        if "state" in kw:
            self._state = str(kw.pop("state"))
            super().configure(cursor="arrow" if self._state == "disabled" else "hand2")
            repaint = True
        if "text" in kw:
            self._text = nice(kw.pop("text"))
            super().configure(width=max(self._natural(), self._min_w))
            repaint = True
        if "width" in kw:
            self._min_w = int(kw["width"])
        if "command" in kw:
            self._command = kw.pop("command")
        result = super().configure(**kw) if kw or not repaint else None
        if repaint:
            self._paint()
        return result

    config = configure

    def cget(self, key):
        if key == "state":
            return self._state
        if key == "text":
            return self._text
        return super().cget(key)

    def __getitem__(self, key):
        return self.cget(key)

    def __setitem__(self, key, value):
        self.configure(**{key: value})


class FlowBar(tk.Frame):
    """Lays children out left to right and wraps onto new rows as needed."""

    def __init__(self, parent, gap=8, **kw):
        super().__init__(parent, bg=parent.cget("bg"), height=40, **kw)
        self.gap = gap
        self.items = []
        self.bind("<Configure>", lambda e: self.reflow(e.width))

    def add(self, widget):
        self.items.append(widget)
        return widget

    def reflow(self, width):
        if width < 20:
            return
        x = y = row = 0
        for item in self.items:
            w, h = item.winfo_reqwidth(), item.winfo_reqheight()
            if x and x + w > width:
                x, y, row = 0, y + row + self.gap, 0
            item.place(x=x, y=y, width=w, height=h)
            x += w + self.gap
            row = max(row, h)
        total = y + row
        if int(self.cget("height")) != total:
            self.configure(height=total)


def apply_ttk(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    for name in ("Treeview", "Studio.Treeview"):
        style.configure(name, background=CARD, foreground=TEXT, fieldbackground=CARD,
                        rowheight=36, borderwidth=0, relief="flat", font=font(10),
                        bordercolor=CARD, lightcolor=CARD, darkcolor=CARD)
        style.layout(name, [("Treeview.treearea", {"sticky": "nswe"})])
        style.configure(name + ".Heading", background="#252a40", foreground=DIM,
                        padding=(4, 9), font=font(9, "semi"), relief="flat",
                        bordercolor="#252a40", lightcolor="#252a40", darkcolor="#252a40")
        style.map(name + ".Heading", background=[("active", "#30374f")], foreground=[("active", TEXT)])
        style.map(name, background=[("selected", SELECT)], foreground=[("selected", "#ffffff")])
    style.configure("TCombobox", padding=(10, 7), fieldbackground=FIELD, background=CARD,
                    foreground=TEXT, arrowcolor=DIM, bordercolor=LINE, lightcolor=FIELD,
                    darkcolor=FIELD, selectbackground=FIELD, selectforeground=TEXT, arrowsize=14)
    style.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", TEXT)],
              background=[("active", "#2c3249"), ("readonly", CARD)],
              selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", TEXT)],
              bordercolor=[("focus", ACCENT)], arrowcolor=[("active", TEXT)])
    root.option_add("*TCombobox*Listbox.background", CARD)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", SELECT)
    root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
    root.option_add("*TCombobox*Listbox.font", font(10))
    for orient in ("Vertical", "Horizontal"):
        name = orient + ".TScrollbar"
        style.configure(name, background="#3a4160", troughcolor=CARD, bordercolor=CARD,
                        lightcolor="#3a4160", darkcolor="#3a4160", arrowcolor=CARD,
                        gripcount=0, arrowsize=10, relief="flat")
        style.map(name, background=[("active", "#56608a")])
        style.layout(name, [(orient + ".Scrollbar.trough", {"sticky": "nswe", "children": [
            (orient + ".Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
    style.configure("Studio.Horizontal.TProgressbar", troughcolor=CARD, background=ACCENT,
                    bordercolor=CARD, lightcolor=ACCENT_SOFT, darkcolor=ACCENT,
                    borderwidth=0, thickness=6, pbarrelief="flat", troughrelief="flat")
    style.configure("Horizontal.TScale", background=ACCENT, troughcolor="#2c3350",
                    bordercolor="#12152a", lightcolor=ACCENT_SOFT, darkcolor=ACCENT, gripcount=0)


def style_menu(menu):
    menu.configure(bg=CARD, fg=TEXT, activebackground=SELECT, activeforeground="#ffffff",
                   bd=0, relief="flat", font=font(10), activeborderwidth=0)


# Windows DWM -------------------------------------------------------------
def _hwnd(window):
    window.update_idletasks()
    user32 = ctypes.windll.user32
    user32.GetParent.restype = ctypes.c_void_p
    user32.GetParent.argtypes = [ctypes.c_void_p]
    return user32.GetParent(window.winfo_id()) or window.winfo_id()


def _dwm(hwnd, attr, value):
    fn = ctypes.windll.dwmapi.DwmSetWindowAttribute
    fn.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
    data = ctypes.c_int(value)
    return fn(hwnd, attr, ctypes.byref(data), ctypes.sizeof(data)) == 0


def _colorref(c):
    r, g, b = rgb(c)
    return r | (g << 8) | (b << 16)


def theme_window(window, caption="#121628"):
    """Dark, tinted native title bar with rounded corners. No-op elsewhere."""
    if sys.platform != "win32":
        return False
    try:
        hwnd = _hwnd(window)
        ok = _dwm(hwnd, 20, 1) or _dwm(hwnd, 19, 1)   # immersive dark mode
        _dwm(hwnd, 33, 2)                              # rounded corners (Win 11)
        _dwm(hwnd, 35, _colorref(caption))             # caption colour (Win 11)
        _dwm(hwnd, 34, _colorref("#3a4468"))           # border colour (Win 11)
        _dwm(hwnd, 36, _colorref("#f5f7ff"))           # caption text (Win 11)
        return ok
    except Exception:
        return False


def set_translucency(window, enabled, alpha=0.9):
    """Let the desktop show faintly through the window. Returns the state applied."""
    try:
        window.attributes("-alpha", alpha if enabled else 1.0)
        return bool(enabled)
    except tk.TclError:
        return False


# Canvas scene ------------------------------------------------------------
class Scene:
    """Interactive controls drawn onto a Tk canvas over a Pillow backdrop."""

    def __init__(self, canvas):
        self.c = canvas
        self.img = None
        self.keep = []
        self.n = 0
        self.fonts = {}
        self.tags = []

    def begin(self, img):
        for tag in self.tags:
            for seq in ("<Enter>", "<Leave>", "<ButtonRelease-1>", "<ButtonPress-1>", "<B1-Motion>"):
                self.c.tag_unbind(tag, seq)
        self.tags = []
        self.c.delete("ui")
        self.keep = []
        self.img = img
        self.pending = []

    def commit(self):
        self.bg = ImageTk.PhotoImage(self.img.convert("RGB"), master=self.c)
        self.c.delete("bg")
        self.c.create_image(0, 0, image=self.bg, anchor="nw", tags="bg")
        self.c.tag_lower("bg")
        for fn in self.pending:
            fn()
        self.pending = []

    def photo(self, img):
        p = ImageTk.PhotoImage(img, master=self.c)
        self.keep.append(p)
        return p

    def measure(self, text, f):
        key = tuple(f)
        if key not in self.fonts:
            self.fonts[key] = tkfont.Font(root=self.c, font=f)
        return self.fonts[key].measure(text)

    def fit(self, text, f, width):
        text = str(text)
        if self.measure(text, f) <= width:
            return text
        while text and self.measure(text + "…", f) > width:
            text = text[:-1]
        return text.rstrip() + "…"

    def text(self, x, y, s, size=10, weight="normal", fill=TEXT, anchor="w", width=None, wrap=None, tags=()):
        f = font(size, weight)
        if width is not None:
            s = self.fit(s, f, width)
        kw = {"width": wrap} if wrap else {}
        return self.c.create_text(x, y, text=s, font=f, fill=fill, anchor=anchor, tags=("ui",) + tuple(tags), **kw)

    def image(self, x, y, img, anchor="nw", tags=()):
        return self.c.create_image(x, y, image=self.photo(img), anchor=anchor, tags=("ui",) + tuple(tags))

    def _tag(self):
        self.n += 1
        tag = f"hit{self.n}"
        self.tags.append(tag)
        return tag

    def hit(self, tag, command, enter=None, leave=None):
        def on(_e):
            self.c.configure(cursor="hand2")
            if enter:
                enter()

        def off(_e):
            self.c.configure(cursor="")
            if leave:
                leave()

        def click(_e):
            self.c.configure(cursor="")
            # Defer so the handler may rebuild the scene safely.
            self.c.after(1, command)
        self.c.tag_bind(tag, "<Enter>", on)
        self.c.tag_bind(tag, "<Leave>", off)
        self.c.tag_bind(tag, "<ButtonRelease-1>", click)

    def _sprite(self, box, make):
        """Opaque crop of the backdrop with a sprite over it (solid hit area)."""
        x0, y0, x1, y1 = [int(v) for v in box]
        crop = self.img.crop((x0, y0, x1, y1))
        make(crop, (0, 0, x1 - x0, y1 - y0))
        return self.photo(crop.convert("RGB"))

    def button(self, x, y, label, command, variant="secondary", h=34, w=None, ico=None, size=10):
        f = font(size, "semi")
        tw = self.measure(label, f) if label else 0
        iw = 16 if ico else 0
        gap = 7 if ico and label else 0
        w = int(w or tw + iw + gap + 32)
        x, y = int(x), int(y)
        fg = BUTTONS[variant][2]
        tag = self._tag()

        def build():
            def make(state):
                def draw(crop, b):
                    crop.alpha_composite(pill(w, h, variant, state))
                    if ico:
                        crop.alpha_composite(icon(ico, iw, fg), (int((w - tw - iw - gap) / 2), (h - iw) // 2))
                return self._sprite((x, y, x + w, y + h), draw)
            a, b = make("normal"), make("hover")
            item = self.c.create_image(x, y, image=a, anchor="nw", tags=("ui", tag))
            if label:
                self.text(x + (w - tw - iw - gap) / 2 + iw + gap, y + h / 2, label, size, "semi", fg, tags=(tag,))
            self.hit(tag, command, lambda: self.c.itemconfigure(item, image=b),
                     lambda: self.c.itemconfigure(item, image=a))
        self.pending.append(build)
        return w

    def button_width(self, label, ico=None, size=10):
        return int(self.measure(label, font(size, "semi")) + (23 if ico else 0) + 32)

    def hotspot(self, box, command, r=10, idle=None, hover=None):
        """Clickable region with optional idle/hover painters. Returns the tag."""
        tag = self._tag()
        x0, y0, x1, y1 = [int(v) for v in box]
        hover = hover or (lambda crop, b: glass(crop, b, r, (255, 255, 255), 26, 30, 70, drop=False))
        a = self._sprite(box, idle or (lambda crop, b: None))
        b = self._sprite(box, hover)
        item = self.c.create_image(x0, y0, image=a, anchor="nw", tags=("ui", tag))
        self.hit(tag, command, lambda: self.c.itemconfigure(item, image=b),
                 lambda: self.c.itemconfigure(item, image=a))
        return tag

    def icon_button(self, cx, cy, name, command, size=18, color=DIM, box=32):
        x0, y0 = int(cx - box / 2), int(cy - box / 2)
        off = (box - size) // 2

        def idle(crop, b):
            crop.alpha_composite(icon(name, size, color), (off, off))

        def hov(crop, b):
            glass(crop, b, box // 2, (255, 255, 255), 34, 30, 60, drop=False)
            crop.alpha_composite(icon(name, size, "#ffffff"), (off, off))
        return self.hotspot((x0, y0, x0 + box, y0 + box), command, idle=idle, hover=hov)
