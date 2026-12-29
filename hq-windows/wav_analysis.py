"""Tkinter-free WAV analysis used by the Qt visualiser and MP4 exporter."""
import pathlib

import numpy as np
import soundfile as sf

SPECTRUM_BARS = 64
MAX_PRIVATE_DOWNLOAD = 512 * 1024 * 1024


def format_clock(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def spectrum_bands(samples, samplerate, bands=SPECTRUM_BARS):
    mono = np.asarray(samples, dtype=np.float32)
    if mono.ndim == 2:
        mono = mono.mean(axis=1)
    if mono.size < 32 or samplerate <= 0:
        return np.zeros(bands, dtype=np.float32)
    mono = np.nan_to_num(mono, nan=0.0, posinf=0.0, neginf=0.0)
    n = int(2 ** np.ceil(np.log2(max(256, mono.size))))
    if mono.size < n:
        mono = np.pad(mono, (0, n - mono.size))
    else:
        mono = mono[:n]
    window = np.hanning(mono.size).astype(np.float32)
    power = np.abs(np.fft.rfft(mono * window))
    freqs = np.fft.rfftfreq(mono.size, 1 / samplerate)
    upper = min(samplerate / 2, 18000)
    if upper <= 40:
        return np.zeros(bands, dtype=np.float32)
    edges = np.geomspace(40, upper, bands + 1)
    values = np.zeros(bands, dtype=np.float32)
    for i, (low, high) in enumerate(zip(edges[:-1], edges[1:])):
        mask = (freqs >= low) & (freqs < high)
        if np.any(mask):
            values[i] = float(np.mean(power[mask]))
    if not np.any(values):
        return values
    rms = float(np.sqrt(np.mean(mono * mono)))
    loudness = min(1.0, rms * 3.2)
    values = np.log1p(values)
    values = values / (np.max(values) + 1e-8)
    return np.clip(values * (0.35 + 0.65 * loudness), 0, 1).astype(np.float32)


class WaveAnalysis:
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
        result = np.zeros(count, dtype=np.float32)
        with sf.SoundFile(self.path, "r") as handle:
            for i in range(count):
                offset = min(total - 1, int(i * total / count))
                handle.seek(offset)
                data = handle.read(min(2048, total - offset), dtype="float32", always_2d=True)
                if data.size:
                    result[i] = min(1.0, float(np.max(np.abs(data))))
        return result

    def window(self, seconds, length=2048):
        offset = max(0, min(self.frames - 1, int(seconds * self.samplerate)))
        with sf.SoundFile(self.path, "r") as handle:
            handle.seek(offset)
            return handle.read(length, dtype="float32", always_2d=True)
