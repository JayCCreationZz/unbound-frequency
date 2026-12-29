"""Media-key mapping tests. Global hooks are not registered off Windows."""
import sys
import unittest

from media_keys import MEDIA_KEYS, MediaKeyListener, shortcut_action, typing_widget


class Dummy:
    def __init__(self, name):
        self._name = name

    def winfo_class(self):
        return self._name


class MediaKeyTests(unittest.TestCase):
    def test_in_app_shortcuts(self):
        self.assertEqual(shortcut_action("space"), "play_pause")
        self.assertEqual(shortcut_action("Left"), "previous")
        self.assertEqual(shortcut_action("Right"), "next")
        self.assertIsNone(shortcut_action("a"))

    def test_typing_widgets_keep_space(self):
        self.assertTrue(typing_widget(Dummy("Entry")))
        self.assertTrue(typing_widget(Dummy("Text")))
        self.assertFalse(typing_widget(Dummy("Canvas")))
        self.assertFalse(typing_widget(None))

    def test_windows_media_vk_codes(self):
        mapping = {action: vk for _id, vk, action in MEDIA_KEYS}
        self.assertEqual(mapping["play_pause"], 0xB3)
        self.assertEqual(mapping["next"], 0xB0)
        self.assertEqual(mapping["previous"], 0xB1)
        self.assertEqual(mapping["stop"], 0xB2)

    def test_listener_degrades_off_windows(self):
        listener = MediaKeyListener()
        started = listener.start(lambda _action: None)
        if sys.platform != "win32":
            self.assertFalse(started)
            self.assertFalse(listener.available)
        listener.stop()


if __name__ == "__main__":
    unittest.main()
