"""Offline full-screen visualiser style rendering tests."""
import unittest

import numpy as np
from PIL import Image

from wav_visualizer import STYLES, render_visual_style


class VisualStyleTests(unittest.TestCase):
    def test_each_style_renders_a_frame(self):
        bars = np.linspace(0.1, 0.9, 40, dtype=np.float32)
        overview = np.linspace(0.05, 0.8, 120, dtype=np.float32)
        cover = Image.new("RGB", (80, 80), (180, 40, 90))
        for style in STYLES:
            frame = render_visual_style(
                style, 640, 360, bars, overview, 1.2, 4.0,
                now=("Static Bloom", "Necrostatic", cover))
            self.assertEqual(frame.size, (640, 360))
            self.assertEqual(frame.mode, "RGB")
            self.assertGreater(len(frame.getcolors(maxcolors=50000) or [1]), 3)

    def test_unknown_style_falls_back_to_bars(self):
        frame = render_visual_style("nope", 320, 180, np.zeros(8), [0.2, 0.4], 0, 1)
        self.assertEqual(frame.size, (320, 180))


if __name__ == "__main__":
    unittest.main()
