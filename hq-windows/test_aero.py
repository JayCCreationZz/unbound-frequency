"""Offline tests for the Aero theme helpers."""
import unittest

import aero


class AeroTests(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(aero.nice("♫  WAV VISUALISER"), "WAV visualiser")
        self.assertEqual(aero.nice("OPEN DISTROKID"), "Open DistroKid")
        self.assertEqual(aero.nice("Already fine"), "Already fine")

    def test_rendering(self):
        cover = aero.cover_for({"name": "Some New Artist"})
        img = aero.backdrop(400, 300, cover)
        aero.glass(img, (10, 10, 390, 290))
        self.assertEqual(img.size, (400, 300))
        self.assertEqual(aero.rounded(cover, 64, 10).getpixel((0, 0))[3], 0)
        self.assertEqual(aero.pill(120, 34, "primary").size, (120, 34))
        self.assertEqual(aero.icon("play", 18).size, (18, 18))
        bundled = aero.cover_for({"slug": "necrostatic", "name": "Necrostatic"})
        self.assertEqual(bundled.size[0], bundled.size[1])


if __name__ == "__main__":
    unittest.main()
