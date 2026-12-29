"""Local pygame WAV playback shared by the Qt visualiser and now-playing bar."""
import pygame

from wav_visualizer import WaveAnalysis, spectrum_bands, SPECTRUM_BARS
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
        if self.playing and pygame.mixer.get_init():
            if not pygame.mixer.music.get_busy():
                self.elapsed = self.analysis.duration
                self.playing = False
                self.paused = False
            else:
                position = pygame.mixer.music.get_pos()
                if position >= 0:
                    self.elapsed = min(self.analysis.duration, self.offset + position / 1000.0)
        if self.playing and not self.paused:
            window = self.analysis.window(self.elapsed)
            bars = spectrum_bands(window, self.analysis.samplerate)
            self.smoothed = 0.4 * bars + 0.6 * self.smoothed
        else:
            self.smoothed *= 0.80
        return self.elapsed, self.smoothed

    def close(self):
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
            try:
                pygame.mixer.music.unload()
            except pygame.error:
                pass
