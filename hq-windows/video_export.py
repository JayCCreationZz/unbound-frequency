"""Render a WAV visualiser clip to MP4 (H.264 + AAC) with bundled ffmpeg.

ffmpeg is provided by imageio-ffmpeg so the packaged Windows EXE does not need a
separate install. See BUILD.md for licence notes.
"""
import os
import pathlib
import shutil
import subprocess
import tempfile
import threading

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

from vis_engine import STYLES, VisState, render_pil
from wav_analysis import WaveAnalysis, spectrum_bands

PRESETS = {
    "vertical": {"label": "9:16 1080×1920  ·  TikTok / Reels / Shorts", "size": (1080, 1920)},
    "landscape": {"label": "16:9 1920×1080  ·  YouTube", "size": (1920, 1080)},
}


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        found = shutil.which("ffmpeg")
        if found:
            return found
        raise RuntimeError(
            "ffmpeg is not available. Install imageio-ffmpeg or put ffmpeg on PATH.")


def _font(size):
    for path in (
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ):
        if os.path.isfile(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _overlay(frame, cover, title, artist, vertical):
    img = frame.convert("RGBA")
    draw = ImageDraw.Draw(img)
    w, h = img.size
    if cover is not None:
        side = int(min(w, h) * (0.42 if vertical else 0.28))
        art = cover.convert("RGB").resize((side, side), Image.LANCZOS).convert("RGBA")
        x = (w - side) // 2 if vertical else 48
        y = 72 if vertical else (h - side) // 2
        img.alpha_composite(art, (x, y))
    title_font = _font(42 if vertical else 36)
    artist_font = _font(26 if vertical else 22)
    tx = 48 if not vertical else 48
    ty = h - (220 if vertical else 120)
    if title:
        draw.text((tx, ty), str(title)[:80], fill=(255, 255, 255, 235), font=title_font)
    if artist:
        draw.text((tx, ty + 52), str(artist)[:80], fill=(255, 180, 200, 230), font=artist_font)
    return img.convert("RGB")


class ExportJob:
    def __init__(self):
        self.cancel = threading.Event()
        self.progress = 0.0
        self.message = ""
        self.error = ""
        self.output = ""
        self.done = False

    def request_cancel(self):
        self.cancel.set()


def export_visualiser(wav_path, output_path, style="bars", preset="landscape",
                      start=0.0, end=None, fps=24, cover=None, title="", artist="",
                      overlay=True, job=None, progress=None):
    """Render frames and mux the selected WAV range into an MP4."""
    from PySide6.QtGui import QGuiApplication
    if QGuiApplication.instance() is None:
        QGuiApplication([])
    job = job or ExportJob()
    style = style if style in STYLES else "bars"
    width, height = PRESETS.get(preset, PRESETS["landscape"])["size"]
    analysis = WaveAnalysis(wav_path, overview_points=min(900, max(240, width // 2)))
    start = max(0.0, float(start or 0))
    end = analysis.duration if end in (None, "") else min(analysis.duration, float(end))
    if end <= start:
        raise ValueError("Clip end must be after the start.")
    duration = end - start
    frames = max(1, int(round(duration * fps)))
    ffmpeg = ffmpeg_exe()
    output = pathlib.Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="uf_hq_export_") as folder:
        folder = pathlib.Path(folder)
        clip = folder / "clip.wav"
        data, rate = sf.read(str(wav_path), dtype="float32", always_2d=True)
        a = int(start * rate)
        b = min(len(data), int(end * rate))
        sf.write(clip, data[a:b], rate)
        silent = folder / "video.mp4"
        cmd = [
            ffmpeg, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
            "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
            "-crf", "20", str(silent),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE)
        state = VisState()
        peaks = None
        beat = 0.0
        prev = 0.0
        try:
            for index in range(frames):
                if job.cancel.is_set():
                    proc.kill()
                    raise RuntimeError("Export cancelled.")
                t = start + index / fps
                window = analysis.window(t)
                bars = spectrum_bands(window, analysis.samplerate)
                peaks = bars if peaks is None else np.maximum(bars, peaks * 0.94)
                energy = float(np.mean(bars[:12]))
                beat = max(beat * 0.86, min(1.0, max(0.0, energy - prev) * 8.0))
                prev = energy
                frame = render_pil(
                    width, height, bars, peaks, window, analysis.overview, t,
                    analysis.duration, cover, style, None, beat, state)
                if overlay:
                    frame = _overlay(frame, cover, title, artist, height > width)
                proc.stdin.write(np.asarray(frame.convert("RGB"), dtype=np.uint8).tobytes())
                job.progress = (index + 1) / frames * 0.9
                job.message = f"Rendering frame {index + 1} of {frames}"
                if progress:
                    progress(job.progress, job.message)
            proc.stdin.close()
            stderr = proc.stderr.read().decode("utf-8", errors="replace")
            proc.stderr.close()
            code = proc.wait(timeout=120)
            if code != 0:
                raise RuntimeError("ffmpeg video encode failed: " + stderr[-400:])
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
            raise

        if job.cancel.is_set():
            raise RuntimeError("Export cancelled.")
        job.message = "Muxing audio"
        job.progress = 0.94
        if progress:
            progress(job.progress, job.message)
        mux = [
            ffmpeg, "-y", "-i", str(silent), "-i", str(clip),
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
            str(output),
        ]
        completed = subprocess.run(mux, capture_output=True, timeout=180)
        if completed.returncode != 0:
            raise RuntimeError(
                "ffmpeg audio mux failed: " + completed.stderr.decode("utf-8", errors="replace")[-400:])
    job.progress = 1.0
    job.message = "Export complete"
    job.output = str(output)
    job.done = True
    if progress:
        progress(1.0, job.message)
    return str(output)
