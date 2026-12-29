"""Offline cover-art validation and fallback tests."""
import pathlib
import tempfile
import unittest

from PIL import Image

import aero
from cover_art import CoverLibrary, inspect_cover, remote_cover_path


class CoverArtTests(unittest.TestCase):
    def test_inspect_accepts_png_and_flags_dimensions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory, "cover.png")
            Image.new("RGB", (3000, 3000), (20, 10, 30)).save(path)
            info = inspect_cover(path)
            self.assertTrue(info["approved_dimensions"])
            self.assertEqual(info["content_type"], "image/png")

    def test_inspect_rejects_empty_and_wrong_type(self):
        with tempfile.TemporaryDirectory() as directory:
            empty = pathlib.Path(directory, "cover.jpg")
            empty.write_bytes(b"")
            with self.assertRaises(ValueError):
                inspect_cover(empty)
            other = pathlib.Path(directory, "cover.gif")
            Image.new("RGB", (32, 32)).save(other)
            with self.assertRaises(ValueError):
                inspect_cover(other)

    def test_remote_path_stays_under_release(self):
        path = remote_cover_path("rel-1", "art.JPEG")
        self.assertTrue(path.startswith("releases/rel-1/"))
        self.assertTrue(path.endswith(".jpg"))

    def test_library_falls_back_to_artist_art(self):
        library = CoverLibrary()
        artist = {"id": "a1", "slug": "necrostatic", "name": "Necrostatic"}
        image = library.resolve({"id": "r1", "title": "Static Bloom"}, artist, "Static Bloom")
        bundled = aero.cover_for(artist, "Static Bloom")
        self.assertEqual(image.size, bundled.size)

    def test_library_prefers_remembered_cover(self):
        library = CoverLibrary()
        custom = Image.new("RGB", (64, 64), (255, 0, 80))
        library.remember("r1", custom)
        got = library.resolve({"id": "r1", "title": "Static Bloom"},
                              {"slug": "necrostatic", "name": "Necrostatic"})
        self.assertEqual(got.getpixel((0, 0)), (255, 0, 80))


if __name__ == "__main__":
    unittest.main()
