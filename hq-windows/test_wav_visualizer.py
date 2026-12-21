"""Offline WAV visualiser tests: generated audio only, no studio tracks or network."""
import pathlib
import sys
import tempfile
import tkinter as tk
import unittest

import numpy as np
import soundfile as sf
from wav_visualizer import WaveAnalysis, VisualizerWindow, spectrum_bands, format_clock


class AudioTests(unittest.TestCase):
    def test_0_and_stereo_silence(self):
        silent = np.zeros((4096, 2), dtype=np.float32)
        bands = spectrum_bands(silent, 44100)
        self.assertEqual(len(bands), 40)
        self.assertEqual(float(np.max(bands)), 0.0)
        self.assertEqual(format_clock(-100), "00:00")
        self.assertEqual(format_clock(134.5), "02:14")

    def test_1khz_signal_generates_spectrum(self):
        rate = 44100
        t = np.arange(4096, dtype=np.float32) / rate
        sine = 0.75 * np.sin(2 * np.pi * 1000 * t)
        bars = spectrum_bands(sine, rate, bands=32)
        self.assertEqual(len(bars), 32)
        self.assertGreater(float(np.max(bars)), 0.9)
        self.assertTrue(np.all(bars >= 0))
        self.assertTrue(np.all(bars <= 1))
        self.assertEqual(len(spectrum_bands(sine, rate, 6)), 6)

    def test_wav_overview_and_mono_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "synthetic.wav"
            sample_rate = 24000
            x = np.arange(sample_rate * 2) / sample_rate
            wave = np.stack([0.2 * np.sin(2 * np.pi * 220 * x),
                             0.7 * np.sin(2 * np.pi * 440 * x)], axis=1)
            sf.write(path, wave, sample_rate, format="WAV", subtype="PCM_16")
            analysis = WaveAnalysis(path, overview_points=200)
            self.assertAlmostEqual(analysis.duration, 2.0, places=3)
            self.assertEqual(analysis.samplerate, sample_rate)
            self.assertEqual(analysis.channels, 2)
            self.assertEqual(analysis.overview.shape, (200,))
            self.assertTrue(np.max(analysis.overview) > 0.5)
            self.assertEqual(analysis.window(0.4).shape, (4096, 2))
            self.assertTrue(np.max(spectrum_bands(
                analysis.window(0.4), sample_rate)) > 0)

    @unittest.skipUnless(sys.platform == "win32", "Only test Tk GUI on Windows CI")
    def test_visualiser_window_constructs_without_audio_hardware(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = pathlib.Path(tmp) / "test.wav"
            x = np.arange(44100, dtype=np.float32) / 44100
            sf.write(file, (0.5 * np.sin(2 * np.pi * 220 * x)), 44100)
            try:
                root = tk.Tk()
            except tk.TclError as error:
                self.skipTest("Windows display unavailable: " + str(error))
            root.withdraw()
            try:
                viewer = VisualizerWindow(root, file)
                self.assertEqual(viewer.analysis.channels, 1)
                self.assertEqual(len(viewer._smoothed), 40)
                viewer._draw_waveform(0.5)
                viewer._draw_spectrum(np.zeros(40, dtype=np.float32))
                viewer.close()
            finally:
                root.destroy()

    def test_not_a_wav_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "text.wav"
            path.write_bytes(b"not audio")
            with self.assertRaises(RuntimeError):
                WaveAnalysis(path)


if __name__ == "__main__":
    unittest.main()
