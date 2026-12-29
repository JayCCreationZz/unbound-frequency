"""Visualiser MP4 export pipeline tests using generated audio only."""
import pathlib
import tempfile
import unittest

import numpy as np
import soundfile as sf

from video_export import PRESETS, export_visualiser, ffmpeg_exe


class VideoExportTests(unittest.TestCase):
    def test_presets(self):
        self.assertEqual(PRESETS["vertical"]["size"], (1080, 1920))
        self.assertEqual(PRESETS["landscape"]["size"], (1920, 1080))

    def test_ffmpeg_is_available(self):
        self.assertTrue(pathlib.Path(ffmpeg_exe()).exists())

    def test_short_clip_exports_mp4(self):
        with tempfile.TemporaryDirectory() as directory:
            wav = pathlib.Path(directory, "clip.wav")
            rate = 16000
            t = np.arange(rate, dtype=np.float32) / rate
            sf.write(wav, 0.3 * np.sin(2 * np.pi * 220 * t), rate)
            out = pathlib.Path(directory, "clip.mp4")
            export_visualiser(
                wav, out, style="bars", preset="landscape",
                start=0.0, end=0.4, fps=8, overlay=False)
            self.assertTrue(out.is_file())
            self.assertGreater(out.stat().st_size, 1000)
            header = out.read_bytes()[:12]
            self.assertIn(b"ftyp", header)


if __name__ == "__main__":
    unittest.main()
