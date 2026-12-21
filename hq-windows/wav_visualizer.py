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


VIS_BG = "#110b19"
VIS_PANEL = "#1d1527"
VIS_GRID = "#493357"
VIS_ACCENT = "#cb90ef"
VIS_SECONDARY = "#69d7ce"
SPECTRUM_BARS = 40
MAX_PRIVATE_DOWNLOAD = 512 * 1024 * 1024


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
        self._smoothed = np.zeros(SPECTRUM_BARS, dtype=np.float32)
        self.analysis = analysis
        self.path = analysis.path
        self.title("UNBOUND FREQUENCY / WAV VISUALISER")
        self.geometry("1040x780")
        self.minsize(730, 570)
        self.configure(bg=VIS_BG)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._build()
        self._timer = self.after(100, self._draw_frame)

    def _build(self):
        heading = tk.Frame(self, bg=VIS_PANEL, padx=24, pady=18)
        heading.pack(fill="x")
        tk.Label(heading, text="UNBOUND FREQUENCY", bg=VIS_PANEL,
                 fg="#f6e6ff", font=("Segoe UI", 20, "bold")).pack(anchor="w")
        tk.Label(heading, text="WAV VISUALISER  /  LOCAL PRIVATE PLAYBACK",
                 bg=VIS_PANEL, fg=VIS_ACCENT,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w")
        tk.Label(heading, text=pathlib.Path(self.path).name, bg=VIS_PANEL,
                 fg="#cbb9d6", font=("Segoe UI", 11)).pack(anchor="w", pady=(10, 0))
        info = tk.Frame(self, bg=VIS_BG, padx=24, pady=14)
        info.pack(fill="x")
        self.readout = tk.Label(info, text="00:00 / " + format_clock(self.analysis.duration),
                                bg=VIS_BG, fg="#eee4f4", font=("Consolas", 13))
        self.readout.pack(side="right")
        tk.Label(info, text=f"{self.analysis.samplerate:,} Hz   •   "
                 f"{self.analysis.channels} channel(s)   •   WAV",
                 bg=VIS_BG, fg="#ad9bbb",
                 font=("Segoe UI", 10)).pack(side="left")
        tk.Label(self, text="TRACK WAVEFORM", bg=VIS_BG, fg="#bea0d0",
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=24, pady=(8, 5))
        self.wave = tk.Canvas(self, bg="#1b1325", bd=0,
                              highlightthickness=1, highlightbackground=VIS_GRID,
                              height=175)
        self.wave.pack(fill="x", padx=24)
        tk.Label(self, text="REACTIVE FREQUENCY SPECTRUM", bg=VIS_BG,
                 fg="#bea0d0", font=("Segoe UI", 10, "bold")).pack(
                     anchor="w", padx=24, pady=(22, 5))
        self.spectrum = tk.Canvas(self, bg="#1b1325", bd=0,
                                  highlightthickness=1,
                                  highlightbackground=VIS_GRID, height=250)
        self.spectrum.pack(fill="both", expand=True, padx=24)
        controls = tk.Frame(self, bg=VIS_BG, padx=24, pady=20)
        controls.pack(fill="x")
        def button(title, action, accent=False):
            b = tk.Button(controls, text=title, command=action,
                          font=("Segoe UI", 10, "bold"), cursor="hand2",
                          bg=VIS_ACCENT if accent else "#382445",
                          fg="#12091a" if accent else "#f5eaff", bd=0,
                          padx=21, pady=12)
            b.pack(side="left", padx=(0, 10))
            return b
        self.toggle = button("PLAY WAV", self.toggle_play, True)
        button("RESTART", self.restart)
        button("STOP", self.stop)
        tk.Label(controls, text="VOLUME", bg=VIS_BG, fg="#c5b0d1",
                 font=("Segoe UI", 9, "bold")).pack(side="left", padx=(16, 5))
        self.volume = tk.DoubleVar(value=75)
        ttk.Scale(controls, from_=0, to=100,
                  orient="horizontal", variable=self.volume,
                  command=lambda value: self._set_volume(float(value) / 100)).pack(
                      side="left", fill="x", expand=True, padx=(0, 6))
        tk.Label(self, text="Spectrum tracks the currently playing WAV. "
                 "Audio is decoded and played locally; nothing is published or uploaded.",
                 bg=VIS_BG, fg="#9784a6", font=("Segoe UI", 9)).pack(
                     anchor="w", padx=24, pady=(0, 12))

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
                self._elapsed = 0.0
                self._playing = True
                self._paused = False
                self._duration_done = False
        except (pygame.error, RuntimeError) as error:
            messagebox.showerror("WAV playback", str(error), parent=self)
            return
        self.toggle.configure(text=("PAUSE" if self._playing else "RESUME"))

    def restart(self):
        self.stop()
        self.toggle_play()

    def stop(self):
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
        self._elapsed = 0.0
        self._playing = False
        self._paused = False
        self.toggle.configure(text="PLAY WAV")

    def _draw_frame(self):
        if self._closing:
            return
        if self._playing and pygame.mixer.get_init():
            if not pygame.mixer.music.get_busy():
                self._elapsed = self.analysis.duration
                self._playing = False
                self._paused = False
                self.toggle.configure(text="PLAY WAV")
            else:
                position = pygame.mixer.music.get_pos()
                if position >= 0:
                    self._elapsed = min(self.analysis.duration, position / 1000)
        current = self._elapsed
        self.readout.configure(
            text=f"{format_clock(current)} / {format_clock(self.analysis.duration)}")
        self._draw_waveform(current)
        if self._playing and not self._paused:
            window = self.analysis.window(current)
            current_bars = spectrum_bands(window, self.analysis.samplerate)
            self._smoothed = 0.4 * current_bars + 0.6 * self._smoothed
        else:
            self._smoothed *= 0.80
        self._draw_spectrum(self._smoothed)
        self._timer = self.after(45, self._draw_frame)

    def _draw_waveform(self, seconds):
        canvas = self.wave
        canvas.delete("all")
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        center = height / 2
        canvas.create_line(0, center, width, center,
                           fill="#523b61", width=1)
        points = self.analysis.overview
        bar_w = width / len(points)
        for index, peak in enumerate(points):
            x = (index + 0.5) * bar_w
            amplitude = max(1.0, peak * (height * 0.43))
            color = VIS_SECONDARY if (
                index / len(points) < seconds / self.analysis.duration
            ) else "#946bad"
            canvas.create_line(x, center - amplitude, x, center + amplitude,
                               fill=color, width=max(1, bar_w * 0.75))
        play_x = width * (seconds / self.analysis.duration)
        canvas.create_line(play_x, 0, play_x, height,
                           fill="#f8d3ff", width=2)

    def _draw_spectrum(self, values):
        canvas = self.spectrum
        canvas.delete("all")
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        floor = height - 19
        usable = max(1, height - 45)
        for div in (0.25, 0.5, 0.75):
            y = floor - div * usable
            canvas.create_line(0, y, width, y, fill="#34243e")
        bar_width = width / max(1, len(values))
        for index, value in enumerate(values):
            amp = min(1.0, float(value))
            x1 = index * bar_width + 2
            x2 = (index + 1) * bar_width - 2
            y = floor - max(2, amp * usable)
            color = VIS_ACCENT if index < 26 else VIS_SECONDARY
            canvas.create_rectangle(x1, y, max(x1 + 1, x2), floor,
                                    fill=color, outline="")
        for index, name in enumerate(("SUB", "BASS", "MID", "TREBLE")):
            canvas.create_text(width * (index + 0.5) / 4, height - 8,
                               text=name, fill="#9983ad",
                               font=("Segoe UI", 9, "bold"))

    def close(self):
        self._closing = True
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
