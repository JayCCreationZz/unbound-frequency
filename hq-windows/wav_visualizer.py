"""Unbound Frequency HQ — private WAV listening and reactive visualiser.

Playback is local using pygame, waveform/spectrum analysis is decoded from WAV
with python-soundfile. No audio or analysis data is uploaded anywhere.
"""
import math
import pathlib
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import numpy as np
import pygame
import soundfile as sf
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps, ImageTk

import aero
from hq_settings import load_settings, save_settings

STYLES = ("bars", "waveform", "radial", "particles")
VIS_BG = "#12152a"
VIS_PANEL = "#171b30"
VIS_GRID = "#2c3350"
VIS_ACCENT = aero.ACCENT
VIS_SECONDARY = aero.AERO
SPECTRUM_BARS = 40
MAX_PRIVATE_DOWNLOAD = 512 * 1024 * 1024
_BAR_COLORS = []
for _i in range(SPECTRUM_BARS):
    _c = aero.mix(VIS_ACCENT, VIS_SECONDARY, _i / (SPECTRUM_BARS - 1))
    _BAR_COLORS.append((aero.hexc(_c), aero.hexc(aero.mix(_c, "#ffffff", 0.55))))


def format_clock(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def spectrum_bands(samples, samplerate, bands=SPECTRUM_BARS):
    """FFT-based reactive amplitude bars, normalised/log-compressed 0..1."""
    mono = np.asarray(samples, dtype=np.float32)
    if mono.ndim == 2:
        mono = mono.mean(axis=1)
    if mono.size < 32 or samplerate <= 0:
        return np.zeros(bands, dtype=np.float32)
    mono = np.nan_to_num(mono, nan=0.0, posinf=0.0, neginf=0.0)
    window = np.hanning(mono.size).astype(np.float32)
    power = np.abs(np.fft.rfft(mono * window))
    freqs = np.fft.rfftfreq(mono.size, 1 / samplerate)
    upper = min(samplerate / 2, 18000)
    if upper <= 35:
        return np.zeros(bands, dtype=np.float32)
    edges = np.geomspace(35, upper, bands + 1)
    values = np.zeros(bands, dtype=np.float32)
    for i, (low, high) in enumerate(zip(edges[:-1], edges[1:])):
        mask = (freqs >= low) & (freqs < high)
        if np.any(mask):
            values[i] = float(np.max(power[mask]))
    if not np.any(values):
        return values
    # Preserve quieter frequencies instead of flattening every bar to a peak.
    # Make the entire display follow track dynamics, not just frequency balance.
    rms = float(np.sqrt(np.mean(mono * mono)))
    loudness = min(1.0, rms * 2.8)
    values = np.sqrt(values / (np.max(values) + 1e-8)) * loudness
    return np.clip(values, 0, 1)


def render_visual_style(style, width, height, values, overview, seconds, duration,
                        now=None, particles=None):
    """Draw one visualiser frame with Pillow so full-screen capture stays smooth."""
    width, height = max(2, int(width)), max(2, int(height))
    scale = 1.0
    if width > 1280 or height > 720:
        scale = min(1280 / width, 720 / height)
    rw, rh = max(2, int(width * scale)), max(2, int(height * scale))
    img = Image.new("RGBA", (rw, rh), (7, 9, 16, 255))
    draw = ImageDraw.Draw(img, "RGBA")
    if now and len(now) > 2 and now[2] is not None:
        wash = ImageOps.fit(now[2].convert("RGB"), (rw, rh)).filter(ImageFilter.GaussianBlur(18))
        wash = ImageEnhance.Brightness(wash).enhance(0.35).convert("RGBA")
        img = Image.blend(img, wash, 0.55)
        draw = ImageDraw.Draw(img, "RGBA")
    bars = np.asarray(values if values is not None else [], dtype=np.float32)
    if bars.size == 0:
        bars = np.zeros(SPECTRUM_BARS, dtype=np.float32)
    style = style if style in STYLES else "bars"
    if style == "bars":
        floor = rh - 36
        usable = max(1, rh - 90)
        bw = rw / max(1, len(bars))
        for i, value in enumerate(bars):
            amp = min(1.0, float(value))
            x1 = i * bw + 2
            x2 = (i + 1) * bw - 2
            y = floor - max(3, amp * usable)
            color = aero.mix(aero.ACCENT, aero.AERO, i / max(1, len(bars) - 1))
            draw.rectangle((x1, y, max(x1 + 1, x2), floor), fill=color + (230,))
    elif style == "waveform":
        points = np.asarray(overview if overview is not None else [0.2], dtype=np.float32)
        if points.size < 2:
            points = np.array([0.2, 0.2], dtype=np.float32)
        xs = np.linspace(0, rw - 1, min(rw, max(32, points.size)))
        sample = np.interp(xs, np.linspace(0, rw - 1, points.size), points)
        mid = rh * 0.46
        progress = 0 if not duration else max(0.0, min(1.0, seconds / duration))
        played = int(progress * (len(xs) - 1))
        upper = [(float(x), mid - max(2.0, float(p) * rh * 0.34)) for x, p in zip(xs, sample)]
        lower = [(float(x), mid + max(2.0, float(p) * rh * 0.34)) for x, p in zip(xs, sample)]
        draw.polygon(upper + lower[::-1], fill=(90, 110, 160, 210))
        if played > 1:
            draw.polygon(upper[:played] + lower[:played][::-1], fill=aero.rgb(aero.AERO) + (230,))
        draw.line((rw * progress, 24, rw * progress, rh - 48), fill="#ffffff", width=2)
        floor = rh - 22
        bw = rw / max(1, len(bars))
        for i, value in enumerate(bars):
            amp = max(3.0, float(value) * 56)
            x1 = i * bw + 1
            draw.rectangle((x1, floor - amp, x1 + max(2, bw - 2), floor),
                           fill=aero.mix(aero.ACCENT, aero.AERO, i / max(1, len(bars) - 1)) + (230,))
    elif style == "radial":
        cx, cy = rw / 2, rh / 2 + 8
        radius = min(rw, rh) * 0.16
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=aero.ACCENT, width=3)
        count = max(1, len(bars))
        for i, value in enumerate(bars):
            angle = (i / count) * math.tau - math.pi / 2
            inner = radius + 8
            outer = inner + 18 + float(value) * min(rw, rh) * 0.28
            x1, y1 = cx + math.cos(angle) * inner, cy + math.sin(angle) * inner
            x2, y2 = cx + math.cos(angle) * outer, cy + math.sin(angle) * outer
            color = aero.mix(aero.ACCENT, aero.AERO, i / max(1, count - 1))
            draw.line((x1, y1, x2, y2), fill=color, width=4)
    else:
        parts = particles
        if parts is None:
            rng = np.random.default_rng(3)
            parts = np.column_stack((
                rng.uniform(0, rw, 90), rng.uniform(0, rh, 90),
                rng.uniform(-0.4, 0.4, 90), rng.uniform(-1.2, -0.2, 90),
                rng.uniform(1.5, 3.2, 90)))
        energy = float(np.mean(bars))
        for i, particle in enumerate(parts):
            band = float(bars[i % len(bars)])
            x = float(particle[0]) * (rw / max(width, 1))
            y = float(particle[1]) * (rh / max(height, 1))
            size = 3.0 + float(particle[4]) + band * 10 + energy * 6
            color = aero.mix(aero.ACCENT, aero.AERO, (i % 17) / 16)
            draw.ellipse((x - size, y - size, x + size, y + size), fill=color + (220,))
    img = img.convert("RGB")
    if scale != 1.0:
        img = img.resize((width, height), Image.BILINEAR)
    return img


class WaveAnalysis:
    """Bounded-memory WAV analysis; never loads a full master into RAM."""
    def __init__(self, path, overview_points=650):
        self.path = str(pathlib.Path(path).resolve())
        info = sf.info(self.path)
        if info.format not in ("WAV", "WAVEX", "RF64"):
            raise ValueError("This visualiser accepts WAV recordings only.")
        if info.frames < 1 or info.samplerate < 1:
            raise ValueError("The WAV recording is empty or invalid.")
        self.samplerate = int(info.samplerate)
        self.frames = int(info.frames)
        self.channels = int(info.channels)
        self.duration = self.frames / self.samplerate
        self.overview = self._overview(overview_points)

    def _overview(self, count):
        total = self.frames
        count = max(1, min(int(count), total))
        # Sample 2048-frame windows across the track, without allocating
        # decoded copies of the entire recording.
        result = np.zeros(count, dtype=np.float32)
        with sf.SoundFile(self.path, "r") as handle:
            for i in range(count):
                offset = min(total - 1, int(i * total / count))
                handle.seek(offset)
                data = handle.read(min(2048, total - offset),
                                   dtype="float32", always_2d=True)
                if data.size:
                    result[i] = min(1.0, float(np.max(np.abs(data))))
        return result

    def window(self, seconds, length=4096):
        offset = max(0, min(self.frames - 1, int(seconds * self.samplerate)))
        with sf.SoundFile(self.path, "r") as handle:
            handle.seek(offset)
            return handle.read(length, dtype="float32", always_2d=True)


class VisualizerWindow(tk.Toplevel):
    """Actual pygame WAV playback with position-driven spectrum and waveform."""
    def __init__(self, parent, path, cleanup=None):
        # Validate the recording before creating a window.
        analysis = WaveAnalysis(path)
        super().__init__(parent)
        self.cleanup = cleanup
        self._closing = False
        self._timer = None
        self._playing = False
        self._paused = False
        self._duration_done = False
        self._elapsed = 0.0
        self._offset = 0.0
        self._docked = False
        self.on_close = None
        self._smoothed = np.zeros(SPECTRUM_BARS, dtype=np.float32)
        self._fullscreen = False
        self._saved_geometry = None
        settings = load_settings()
        style = settings.get("visualiser_style") or "bars"
        self._style = style if style in STYLES else "bars"
        self._hide_chrome = bool(settings.get("hide_visualiser_chrome"))
        self._particles = None
        self.analysis = analysis
        self.path = analysis.path
        aero.init_fonts(self)
        self.title("WAV Visualiser · Unbound Frequency HQ")
        self.geometry(f"1180x{min(780, max(570, self.winfo_screenheight() - 90))}")
        self.minsize(860, 570)
        self.configure(bg=VIS_BG)
        aero.theme_window(self)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._build()
        self.bind("<F11>", lambda _e: self.toggle_fullscreen())
        self.bind("<Escape>", lambda _e: self.exit_fullscreen())
        self.bind("<Key-h>", lambda _e: self.toggle_chrome())
        self.bind("<Key-H>", lambda _e: self.toggle_chrome())
        self._timer = self.after(100, self._draw_frame)

    def _build(self):
        self.header = tk.Canvas(self, height=176, bg=VIS_BG, highlightthickness=0, bd=0)
        self.header.pack(fill="x")
        self._scene = aero.Scene(self.header)
        self._now = (pathlib.Path(self.path).stem, "Local WAV",
                     aero.generated_cover(pathlib.Path(self.path).stem))
        self.header.bind("<Configure>", lambda e: self._paint_header())
        self.readout = tk.StringVar(master=self, value="00:00 / " + format_clock(self.analysis.duration))

        self.foot = tk.Label(self, text="Spectrum tracks the currently playing WAV. "
                        "Audio is decoded and played locally; nothing is published or uploaded.",
                        bg=VIS_BG, fg=aero.FAINT, font=aero.font(9))
        self.foot.pack(side="bottom", anchor="w", padx=24, pady=(0, 10))
        self.controls = tk.Frame(self, bg=VIS_BG, padx=24, pady=14)
        self.controls.pack(side="bottom", fill="x")
        controls = self.controls

        def button(title, action, variant="secondary"):
            b = aero.GlassButton(controls, title, action, variant)
            b.pack(side="left", padx=(0, 8))
            return b
        self.toggle = button("Play", self.toggle_play, "primary")
        self.toggle.configure(width=96)
        button("Restart", self.restart)
        button("Stop", self.stop)
        fs = button("Full screen", self.toggle_fullscreen, "aero")
        fs.configure(width=118)
        self.style_box = ttk.Combobox(controls, values=STYLES, state="readonly", width=11, font=aero.font(9))
        self.style_box.set(self._style)
        self.style_box.pack(side="left", padx=(8, 8))
        self.style_box.bind("<<ComboboxSelected>>", lambda _e: self.set_style(self.style_box.get()))
        self.chrome_var = tk.BooleanVar(master=self, value=self._hide_chrome)
        tk.Checkbutton(controls, text="Hide chrome", variable=self.chrome_var,
                       command=self._apply_chrome, bg=VIS_BG, fg=aero.DIM,
                       selectcolor=VIS_PANEL, activebackground=VIS_BG,
                       activeforeground=aero.TEXT, font=aero.font(9)).pack(side="left")
        if hasattr(self.master, "attach_player"):
            aero.GlassButton(controls, "Minimise to player", self.minimise_to_bar, "ghost").pack(side="right")
        self.stage = tk.Canvas(self, bg="#070910", highlightthickness=0, bd=0)
        self._stage_photo = None
        tk.Label(controls, text="Volume", bg=VIS_BG, fg=aero.DIM,
                 font=aero.font(9, "semi")).pack(side="left", padx=(12, 6))
        self.volume = tk.DoubleVar(master=self, value=75)
        ttk.Scale(controls, from_=0, to=100,
                  orient="horizontal", variable=self.volume,
                  command=lambda value: self._set_volume(float(value) / 100)).pack(
                      side="left", fill="x", expand=True, padx=(0, 14))

        self.wave_label = tk.Label(self, text="Waveform  ·  click to seek", bg=VIS_BG, fg=aero.DIM,
                 font=aero.font(9, "semi"))
        self.wave_label.pack(anchor="w", padx=24, pady=(4, 6))
        self.wave = tk.Canvas(self, bg=VIS_PANEL, bd=0, highlightthickness=0, height=130, cursor="hand2")
        self.wave.pack(fill="x", padx=24)
        self.wave.bind("<ButtonRelease-1>", lambda e: self.seek(e.x / max(1, self.wave.winfo_width())))
        self.spectrum_label = tk.Label(self, text="Reactive frequency spectrum", bg=VIS_BG,
                 fg=aero.DIM, font=aero.font(9, "semi"))
        self.spectrum_label.pack(anchor="w", padx=24, pady=(14, 6))
        self.spectrum = tk.Canvas(self, bg=VIS_PANEL, bd=0, highlightthickness=0, height=160)
        self.spectrum.pack(fill="both", expand=True, padx=24)

    def set_now_playing(self, title, subtitle, art):
        self._now = (title, subtitle, art)
        self._paint_header()

    def _paint_header(self):
        w, h = self.header.winfo_width(), 176
        if w < 100:
            return
        title, sub, art = self._now
        img = aero.backdrop(w, h, art)
        fade = Image.new("RGBA", (w, h), aero.rgb(VIS_BG) + (255,))
        fade.putalpha(aero._alpha_grad(w, h, [(0, 40), (0.55, 110), (1, 255)]))
        img.alpha_composite(fade)
        box = (24, 20, 164, 160)
        aero.shadow(img, box, 16, 10, 170)
        aero.paste(img, aero.rounded(art, 140, 16), 24, 20)
        s = self._scene
        s.begin(img)
        s.text(188, 46, "NOW PLAYING  ·  LOCAL PRIVATE PLAYBACK", 8, "bold", aero.ACCENT_SOFT)
        s.text(186, 80, title, 24, "bold", width=w - 400)
        s.text(188, 114, sub, 12, fill="#dfe4f5", width=w - 400)
        s.text(188, 140, f"{self.analysis.samplerate:,} Hz  ·  {self.analysis.channels} channel(s)  ·  WAV",
               9, fill=aero.DIM)
        self._clock = s.text(w - 26, 132, self.readout.get(), 15, "semi", anchor="e")
        s.commit()

    def minimise_to_bar(self):
        """Hide the window but keep playback running in the now-playing bar."""
        self._docked = True
        self.withdraw()

    def restore(self):
        self._docked = False
        self.deiconify()
        self.lift()

    def seek(self, fraction):
        target = max(0.0, min(0.999, float(fraction))) * self.analysis.duration
        try:
            self._prepare_mixer()
            if not (self._playing or self._paused):
                pygame.mixer.music.load(self.path)
            pygame.mixer.music.play(start=target)
        except (pygame.error, RuntimeError) as error:
            messagebox.showerror("WAV playback", str(error), parent=self._dialog_parent())
            return
        self._offset = self._elapsed = target
        self._playing, self._paused, self._duration_done = True, False, False
        self.toggle.configure(text="Pause")

    def _dialog_parent(self):
        return self.master if self._docked else self

    def _prepare_mixer(self):
        if not pygame.mixer.get_init():
            try:
                pygame.mixer.init(frequency=self.analysis.samplerate,
                                  size=-16, channels=min(self.analysis.channels, 2))
            except pygame.error as error:
                raise RuntimeError("Windows audio output is unavailable: " + str(error))
        pygame.mixer.music.set_volume(self.volume.get() / 100)

    def _set_volume(self, value):
        if pygame.mixer.get_init():
            pygame.mixer.music.set_volume(max(0, min(1, value)))

    def toggle_play(self):
        try:
            self._prepare_mixer()
            if self._paused:
                pygame.mixer.music.unpause()
                self._paused = False
                self._playing = True
            elif self._playing:
                pygame.mixer.music.pause()
                self._paused = True
                self._playing = False
            else:
                pygame.mixer.music.load(self.path)
                pygame.mixer.music.play()
                self._elapsed = self._offset = 0.0
                self._playing = True
                self._paused = False
                self._duration_done = False
        except (pygame.error, RuntimeError) as error:
            messagebox.showerror("WAV playback", str(error), parent=self._dialog_parent())
            return
        self.toggle.configure(text=("Pause" if self._playing else "Resume"))

    def restart(self):
        self.stop()
        self.toggle_play()

    def stop(self):
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
        self._elapsed = 0.0
        self._playing = False
        self._paused = False
        self.toggle.configure(text="Play")

    def _draw_frame(self):
        if self._closing:
            return
        if self._playing and pygame.mixer.get_init():
            if not pygame.mixer.music.get_busy():
                self._elapsed = self.analysis.duration
                self._playing = False
                self._paused = False
                self.toggle.configure(text="Play")
            else:
                position = pygame.mixer.music.get_pos()
                if position >= 0:
                    self._elapsed = min(self.analysis.duration, self._offset + position / 1000)
        current = self._elapsed
        if self._docked:
            self._timer = self.after(150, self._draw_frame)
            return
        self.readout.set(f"{format_clock(current)} / {format_clock(self.analysis.duration)}")
        if getattr(self, "_clock", None):
            self.header.itemconfigure(self._clock, text=self.readout.get())
        if self._playing and not self._paused:
            window = self.analysis.window(current)
            current_bars = spectrum_bands(window, self.analysis.samplerate)
            self._smoothed = 0.4 * current_bars + 0.6 * self._smoothed
        else:
            self._smoothed *= 0.80
        if self._fullscreen:
            self._draw_stage(current, self._smoothed)
        else:
            self._draw_waveform(current)
            self._draw_spectrum(self._smoothed)
        delay = 33 if self._fullscreen else 45
        self._timer = self.after(delay, self._draw_frame)

    def set_style(self, style):
        if style not in STYLES:
            return
        self._style = style
        if hasattr(self, "style_box"):
            self.style_box.set(style)
        save_settings({"visualiser_style": style})

    def toggle_chrome(self):
        self.chrome_var.set(not self.chrome_var.get())
        self._apply_chrome()

    def _apply_chrome(self):
        self._hide_chrome = bool(self.chrome_var.get())
        save_settings({"hide_visualiser_chrome": self._hide_chrome})
        if self._fullscreen:
            self._layout_fullscreen()

    def toggle_fullscreen(self):
        if self._fullscreen:
            self.exit_fullscreen()
        else:
            self.enter_fullscreen()

    def enter_fullscreen(self):
        if self._docked:
            self.restore()
        self._saved_geometry = self.geometry()
        self._fullscreen = True
        try:
            self.attributes("-fullscreen", True)
        except tk.TclError:
            self.state("zoomed")
        self._layout_fullscreen()
        self.focus_set()

    def exit_fullscreen(self):
        if not self._fullscreen:
            return
        self._fullscreen = False
        try:
            self.attributes("-fullscreen", False)
        except tk.TclError:
            pass
        if self._saved_geometry:
            self.geometry(self._saved_geometry)
        self._layout_windowed()

    def _layout_fullscreen(self):
        for widget in (self.header, self.wave_label, self.wave,
                       self.spectrum_label, self.spectrum, self.foot, self.controls, self.stage):
            widget.pack_forget()
        if not self._hide_chrome:
            self.controls.pack(side="bottom", fill="x")
        self.stage.pack(fill="both", expand=True)

    def _layout_windowed(self):
        self.stage.pack_forget()
        self.controls.pack_forget()
        self.header.pack(fill="x")
        self.foot.pack(side="bottom", anchor="w", padx=24, pady=(0, 10))
        self.controls.pack(side="bottom", fill="x")
        self.wave_label.pack(anchor="w", padx=24, pady=(4, 6))
        self.wave.pack(fill="x", padx=24)
        self.spectrum_label.pack(anchor="w", padx=24, pady=(14, 6))
        self.spectrum.pack(fill="both", expand=True, padx=24)

    def _draw_stage(self, seconds, values):
        canvas = self.stage
        width = max(2, canvas.winfo_width())
        height = max(2, canvas.winfo_height())
        image = render_visual_style(
            self._style, width, height, values, self.analysis.overview,
            seconds, self.analysis.duration, self._now, particles=self._ensure_particles(width, height, values))
        self._stage_photo = ImageTk.PhotoImage(image, master=canvas)
        canvas.delete("all")
        canvas.create_image(0, 0, image=self._stage_photo, anchor="nw")
        if not self._hide_chrome:
            canvas.create_text(24, 28, text=self._now[0], fill="#ffffff",
                               font=aero.font(18, "bold"), anchor="w")
            canvas.create_text(24, 54, text=f"{format_clock(seconds)}  ·  {self._style}  ·  F11 / Esc",
                               fill=aero.DIM, font=aero.font(10), anchor="w")

    def _ensure_particles(self, width, height, values):
        count = 110
        stale = (
            self._particles is None
            or len(self._particles) != count
            or getattr(self, "_particle_box", None) != (width, height)
        )
        if stale:
            rng = np.random.default_rng(7)
            self._particles = np.column_stack((
                rng.uniform(0, width, count),
                rng.uniform(0, height, count),
                rng.uniform(-0.8, 0.8, count),
                rng.uniform(-1.6, 1.6, count),
                rng.uniform(1.8, 3.8, count),
            ))
            self._particle_box = (width, height)
        energy = float(np.mean(values)) if len(values) else 0.0
        parts = self._particles
        parts[:, 0] = np.mod(parts[:, 0] + parts[:, 2] * (1.4 + energy * 5), max(1, width))
        parts[:, 1] = np.mod(parts[:, 1] + parts[:, 3] * (1.2 + energy * 5), max(1, height))
        self._particles = parts
        return parts

    def _draw_waveform(self, seconds):
        canvas = self.wave
        canvas.delete("all")
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        center = height / 2
        canvas.create_line(0, center, width, center,
                           fill=VIS_GRID, width=1)
        points = self.analysis.overview
        bar_w = width / len(points)
        for index, peak in enumerate(points):
            x = (index + 0.5) * bar_w
            amplitude = max(1.0, peak * (height * 0.43))
            color = VIS_SECONDARY if (
                index / len(points) < seconds / self.analysis.duration
            ) else "#56608a"
            canvas.create_line(x, center - amplitude, x, center + amplitude,
                               fill=color, width=max(1, bar_w * 0.75))
        play_x = width * (seconds / self.analysis.duration)
        canvas.create_line(play_x, 0, play_x, height,
                           fill="#ffffff", width=2)

    def _draw_spectrum(self, values):
        canvas = self.spectrum
        canvas.delete("all")
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        floor = height - 19
        usable = max(1, height - 45)
        for div in (0.25, 0.5, 0.75):
            y = floor - div * usable
            canvas.create_line(0, y, width, y, fill="#232842")
        bar_width = width / max(1, len(values))
        for index, value in enumerate(values):
            amp = min(1.0, float(value))
            x1 = index * bar_width + 2
            x2 = (index + 1) * bar_width - 2
            y = floor - max(2, amp * usable)
            color = _BAR_COLORS[index % len(_BAR_COLORS)]
            canvas.create_rectangle(x1, y, max(x1 + 1, x2), floor,
                                    fill=color[0], outline="")
            canvas.create_rectangle(x1, y, max(x1 + 1, x2), min(floor, y + 3),
                                    fill=color[1], outline="")
        for index, name in enumerate(("SUB", "BASS", "MID", "TREBLE")):
            canvas.create_text(width * (index + 0.5) / 4, height - 8,
                               text=name, fill=aero.FAINT,
                               font=aero.font(8, "semi"))

    def close(self):
        self._closing = True
        if self._fullscreen:
            try:
                self.attributes("-fullscreen", False)
            except tk.TclError:
                pass
        if self._timer is not None:
            try:
                self.after_cancel(self._timer)
            except tk.TclError:
                pass
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
        self.destroy()
        if self.cleanup:
            self.cleanup()
        if self.on_close:
            self.on_close()
