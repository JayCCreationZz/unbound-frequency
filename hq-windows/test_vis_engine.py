"""Improved visualiser styles and beat-aware analysis."""
import os
import unittest

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QGuiApplication
from vis_engine import STYLES, VisState, render_frame, render_pil
from wav_analysis import spectrum_bands


class VisEngineTests(unittest.TestCase):
    def test_log_bands_and_styles(self):
        rate = 22050
        t = np.arange(2048, dtype=np.float32) / rate
        samples = np.column_stack((
            0.4 * np.sin(2 * np.pi * 220 * t),
            0.3 * np.sin(2 * np.pi * 880 * t),
        ))
        QGuiApplication.instance() or QGuiApplication([])
        bars = spectrum_bands(samples, rate)
        self.assertEqual(len(bars), 64)
        self.assertGreater(float(np.max(bars)), 0.2)
        state = VisState()
        for style in STYLES:
            frame = render_frame(320, 180, bars, bars, samples, np.linspace(0.1, 0.8, 40),
                                 0.4, 2.0, None, style, {"sensitivity": 1.1, "intensity": 0.8},
                                 0.7, state)
            self.assertEqual(frame.width(), 320)
            self.assertEqual(frame.height(), 180)
        image = render_pil(240, 140, bars, bars, samples, [0.2, 0.5], 0.2, 1.0, style="ring")
        self.assertEqual(image.size, (240, 140))


if __name__ == "__main__":
    unittest.main()
