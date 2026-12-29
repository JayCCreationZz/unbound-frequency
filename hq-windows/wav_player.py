"""Local pygame WAV playback shared by the Qt visualiser and now-playing bar."""
import pygame

from wav_analysis import WaveAnalysis, spectrum_bands, SPECTRUM_BARS
import numpy as np


class WavPlayer:
    def __init__(self, path):
        self.analysis = WaveAnalysis(path)
        self.path = self.analysis.path
        self.playing = False
        self.paused = False
        self.elapsed = 0.0
        self.offset = 0.0
        self.volume = 0.75
        self.smoothed = np.zeros(SPECTRUM_BARS, dtype=np.float32)
        self.peaks = np.zeros(SPECTRUM_BARS, dtype=np.float32)
        self.prev_energy = 0.0
        self.beat = 0.0
        self.samples = np.zeros((256, 2), dtype=np.float32)

    def _mixer(self):
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=self.analysis.samplerate, size=-16,
                              channels=min(self.analysis.channels, 2))
        pygame.mixer.music.set_volume(self.volume)

    def set_volume(self, value):
        self.volume = max(0.0, min(1.0, float(value)))
        if pygame.mixer.get_init():
            pygame.mixer.music.set_volume(self.volume)

    def play(self):
        self._mixer()
        if self.paused:
            pygame.mixer.music.unpause()
            self.paused = False
            self.playing = True
            return
        if self.playing:
            pygame.mixer.music.pause()
            self.paused = True
            self.playing = False
            return
        pygame.mixer.music.load(self.path)
        pygame.mixer.music.play(start=self.offset)
        self.playing = True
        self.paused = False

    def stop(self):
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
        self.playing = False
        self.paused = False
        self.elapsed = 0.0
        self.offset = 0.0

    def seek(self, fraction):
        target = max(0.0, min(0.999, float(fraction))) * self.analysis.duration
        self._mixer()
        pygame.mixer.music.load(self.path)
        pygame.mixer.music.play(start=target)
        self.offset = self.elapsed = target
        self.playing = True
        self.paused = False

    def tick(self):
        # Playback clock comes from the mixer position, not accumulated frame time.
        if self.playing and pygame.mixer.get_init():
            if not pygame.mixer.music.get_busy():
                self.elapsed = self.analysis.duration
                self.playing = False
                self.paused = False
            else:
                position = pygame.mixer.music.get_pos()
                if position >= 0:
                    self.elapsed = min(self.analysis.duration, self.offset + position / 1000.0)
        window = self.analysis.window(self.elapsed, 2048)
        self.samples = window
        if self.playing and not self.paused:
            bars = spectrum_bands(window, self.analysis.samplerate)
            attack = np.maximum(bars, self.smoothed)
            release = self.smoothed * 0.82 + bars * 0.18
            self.smoothed = np.where(bars > self.smoothed, self.smoothed * 0.35 + bars * 0.65, release)
            self.peaks = np.maximum(bars, self.peaks * 0.94)
            energy = float(np.mean(bars[:12]))
            flux = max(0.0, energy - self.prev_energy)
            self.prev_energy = energy
            self.beat = max(self.beat * 0.86, min(1.0, flux * 8.0))
        else:
            self.smoothed *= 0.84
            self.peaks *= 0.96
            self.beat *= 0.9
        return self.elapsed, self.smoothed

    def close(self):
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
            try:
                pygame.mixer.music.unload()
            except pygame.error:
                pass
