"""Improved visualiser renderer shared by the live Qt view and MP4 export."""
import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QBrush, QLinearGradient, QRadialGradient

from art_kit import palette_from_cover

STYLES = (
    "bars", "waveform", "radial", "particles",
    "terrain", "ring", "scope", "starfield",
)
PRESETS = {
    "studio": {"sensitivity": 1.0, "intensity": 0.7, "color_mode": "cover"},
    "club": {"sensitivity": 1.35, "intensity": 1.0, "color_mode": "neon"},
    "soft": {"sensitivity": 0.8, "intensity": 0.45, "color_mode": "cover"},
}


class VisState:
    def __init__(self):
        self.trail = None
        self.history = []
        self.stars = None
        self.terrain = None


def _qcolor(rgb, alpha=255):
    return QColor(int(rgb[0]), int(rgb[1]), int(rgb[2]), int(alpha))


def _colors(cover, mode):
    primary, secondary, wash = palette_from_cover(cover)
    if mode == "neon":
        return (255, 61, 110), (76, 201, 255), (10, 12, 22)
    if mode == "mono":
        return (235, 238, 255), (150, 160, 190), (8, 10, 16)
    return primary, secondary, wash


def render_frame(width, height, bars, peaks, samples, overview, seconds, duration,
                 cover=None, style="bars", settings=None, beat=0.0, state=None):
    settings = dict(PRESETS["studio"], **(settings or {}))
    state = state or VisState()
    width, height = max(32, int(width)), max(32, int(height))
    image = QImage(width, height, QImage.Format_RGB32)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    primary, secondary, wash = _colors(cover, settings.get("color_mode", "cover"))
    sensitivity = float(settings.get("sensitivity", 1.0))
    intensity = float(settings.get("intensity", 0.7))
    bars = np.clip(np.asarray(bars, dtype=np.float32) * sensitivity, 0, 1.4)
    peaks = np.asarray(peaks if peaks is not None else bars, dtype=np.float32)
    shake = int(beat * 7 * intensity)
    painter.fillRect(0, 0, width, height, _qcolor(wash))
    if cover is not None:
        painter.setOpacity(0.28 + 0.12 * beat)
        # Cover wash is painted by the caller when a QImage is easier; keep a colour field here.
        painter.setOpacity(1)
    if state.trail is not None and state.trail.size() == image.size():
        painter.setOpacity(0.28 * intensity)
        painter.drawImage(shake, shake, state.trail)
        painter.setOpacity(1)
    style = style if style in STYLES else "bars"
    painter.translate(shake, -shake // 2)
    if beat > 0.55:
        painter.fillRect(-20, -20, width + 40, height + 40, _qcolor(primary, int(40 * beat * intensity)))
    if style == "bars":
        _bars(painter, width, height, bars, peaks, primary, secondary)
    elif style == "waveform":
        _waveform(painter, width, height, overview, seconds, duration, primary, secondary)
    elif style == "radial":
        _radial(painter, width, height, bars, primary, secondary, beat)
    elif style == "particles":
        _particles(painter, width, height, bars, primary, secondary, beat, state)
    elif style == "terrain":
        _terrain(painter, width, height, bars, primary, secondary, state)
    elif style == "ring":
        _ring(painter, width, height, bars, cover, primary, secondary, beat)
    elif style == "scope":
        _scope(painter, width, height, samples, primary, secondary)
    else:
        _starfield(painter, width, height, bars, primary, secondary, beat, state)
    painter.end()
    state.trail = image.copy()
    return image


def _bars(p, w, h, bars, peaks, primary, secondary):
    n = max(1, len(bars))
    gap = 3
    bw = max(2, (w - 40) / n - gap)
    floor = h - 28
    for i, value in enumerate(bars):
        amp = float(value)
        bh = max(3, amp * (h - 70))
        x = 20 + i * (bw + gap)
        color = QColor(*[int(primary[c] + (secondary[c] - primary[c]) * i / n) for c in range(3)])
        glow = QColor(color)
        glow.setAlpha(70)
        p.fillRect(QRectF(x - 1, floor - bh - 4, bw + 2, bh + 4), glow)
        p.fillRect(QRectF(x, floor - bh, bw, bh), color)
        peak = float(peaks[i]) if i < len(peaks) else amp
        py = floor - max(3, peak * (h - 70))
        p.fillRect(QRectF(x, py, bw, 3), QColor(255, 255, 255, 200))


def _waveform(p, w, h, overview, seconds, duration, primary, secondary):
    points = np.asarray(overview if overview is not None else [0.2], dtype=np.float32)
    mid = h * 0.5
    progress = 0 if not duration else max(0.0, min(1.0, seconds / duration))
    path_top = []
    for i, peak in enumerate(points):
        x = 16 + (w - 32) * i / max(1, len(points) - 1)
        amp = max(2.0, float(peak) * h * 0.36)
        path_top.append(QPointF(x, mid - amp))
    p.setPen(QPen(_qcolor(secondary), 2))
    for i in range(1, len(path_top)):
        p.drawLine(path_top[i - 1], path_top[i])
        p.drawLine(QPointF(path_top[i - 1].x(), mid + (mid - path_top[i - 1].y())),
                   QPointF(path_top[i].x(), mid + (mid - path_top[i].y())))
    x = 16 + (w - 32) * progress
    p.setPen(QPen(QColor(255, 255, 255), 2))
    p.drawLine(QPointF(x, 16), QPointF(x, h - 16))
    p.setPen(QPen(_qcolor(primary), 3))
    p.drawLine(QPointF(16, mid), QPointF(x, mid))


def _radial(p, w, h, bars, primary, secondary, beat):
    cx, cy = w / 2, h / 2
    radius = min(w, h) * (0.16 + 0.03 * beat)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(_qcolor(primary), 3))
    p.drawEllipse(QPointF(cx, cy), radius, radius)
    n = max(1, len(bars))
    for i, value in enumerate(bars):
        angle = (i / n) * math.tau - math.pi / 2
        inner = radius + 8
        outer = inner + 12 + float(value) * min(w, h) * 0.28
        color = QColor(*[int(primary[c] + (secondary[c] - primary[c]) * i / n) for c in range(3)])
        p.setPen(QPen(color, 3))
        p.drawLine(QPointF(cx + math.cos(angle) * inner, cy + math.sin(angle) * inner),
                   QPointF(cx + math.cos(angle) * outer, cy + math.sin(angle) * outer))


def _particles(p, w, h, bars, primary, secondary, beat, state):
    if not hasattr(state, "dots") or state.dots is None:
        rng = np.random.default_rng(4)
        state.dots = rng.random((90, 3))
    energy = float(np.mean(bars)) if len(bars) else 0
    state.dots[:, 1] = np.mod(state.dots[:, 1] - 0.004 - energy * 0.01 - beat * 0.01, 1)
    state.dots[:, 0] = np.mod(state.dots[:, 0] + (state.dots[:, 2] - 0.5) * 0.004, 1)
    for i, dot in enumerate(state.dots):
        band = float(bars[i % max(1, len(bars))]) if len(bars) else 0.2
        size = 3 + band * 10 + beat * 6
        color = _qcolor(primary if i % 2 == 0 else secondary, 210)
        p.setBrush(color)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(dot[0] * w, dot[1] * h), size, size)


def _terrain(p, w, h, bars, primary, secondary, state):
    row = np.asarray(bars, dtype=np.float32)
    state.history.append(row.copy())
    state.history = state.history[-28:]
    rows = state.history
    for r, values in enumerate(rows):
        depth = r / max(1, len(rows) - 1)
        ybase = h * (0.28 + depth * 0.62)
        scale = 0.35 + depth * 0.65
        p.setPen(QPen(_qcolor(primary if r == len(rows) - 1 else secondary, int(80 + 140 * depth)), 2))
        last = None
        for i, value in enumerate(values):
            x = w * (0.08 + 0.84 * i / max(1, len(values) - 1))
            y = ybase - float(value) * h * 0.22 * scale
            if last:
                p.drawLine(last, QPointF(x, y))
            last = QPointF(x, y)


def _ring(p, w, h, bars, cover, primary, secondary, beat):
    cx, cy = w / 2, h / 2
    side = min(w, h) * (0.34 + 0.03 * beat)
    if cover is not None:
        qimg = _pil_image(cover, int(side), int(side))
        p.drawImage(QRectF(cx - side / 2, cy - side / 2, side, side), qimg)
    n = max(1, len(bars))
    radius = side * 0.62
    for i, value in enumerate(bars):
        angle = (i / n) * math.tau - math.pi / 2
        outer = radius + 8 + float(value) * min(w, h) * 0.16
        p.setPen(QPen(_qcolor(primary if i % 2 == 0 else secondary), 3))
        p.drawLine(QPointF(cx + math.cos(angle) * radius, cy + math.sin(angle) * radius),
                   QPointF(cx + math.cos(angle) * outer, cy + math.sin(angle) * outer))


def _scope(p, w, h, samples, primary, secondary):
    data = np.asarray(samples if samples is not None else np.zeros((64, 2)), dtype=np.float32)
    if data.ndim == 1:
        data = np.column_stack((data, data))
    if data.shape[0] < 2:
        return
    step = max(1, data.shape[0] // 400)
    pts = data[::step]
    p.setPen(QPen(_qcolor(primary), 2))
    last = None
    for sample in pts:
        x = w * 0.5 + float(sample[0]) * w * 0.38
        y = h * 0.5 - float(sample[1] if sample.shape[0] > 1 else sample[0]) * h * 0.38
        point = QPointF(x, y)
        if last:
            p.drawLine(last, point)
        last = point
    p.setPen(QPen(_qcolor(secondary, 160), 1))
    p.drawLine(QPointF(w * 0.1, h * 0.5), QPointF(w * 0.9, h * 0.5))


def _starfield(p, w, h, bars, primary, secondary, beat, state):
    if state.stars is None:
        rng = np.random.default_rng(9)
        state.stars = rng.random((140, 3))
    speed = 0.004 + float(np.mean(bars)) * 0.02 + beat * 0.02
    state.stars[:, 2] = np.mod(state.stars[:, 2] + speed, 1)
    cx, cy = w / 2, h / 2
    for star in state.stars:
        z = 0.15 + star[2]
        x = cx + (star[0] - 0.5) * w * z * 1.6
        y = cy + (star[1] - 0.5) * h * z * 1.6
        size = 1.2 + z * 3.5 + beat * 2
        p.setBrush(_qcolor(primary if star[0] > 0.5 else secondary, int(120 + 120 * z)))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(x, y), size, size)


def _pil_image(cover, w, h):
    from PIL import Image
    rgb = cover.convert("RGB").resize((max(2, w), max(2, h)), Image.LANCZOS)
    data = rgb.tobytes("raw", "RGB")
    image = QImage(data, rgb.width, rgb.height, rgb.width * 3, QImage.Format_RGB888)
    return image.copy()


def render_pil(*args, **kwargs):
    image = render_frame(*args, **kwargs)
    image = image.convertToFormat(QImage.Format_RGB888)
    width, height = image.width(), image.height()
    ptr = image.constBits()
    buf = np.frombuffer(ptr, dtype=np.uint8, count=image.bytesPerLine() * height)
    rgb = buf.reshape(height, image.bytesPerLine())[:, :width * 3].reshape(height, width, 3)
    from PIL import Image
    return Image.fromarray(rgb.copy(), "RGB")
