"""The packaged Qt entrypoint must import without tkinter."""
import subprocess
import sys
import unittest


class QtImportTests(unittest.TestCase):
    def test_qt_entrypoint_does_not_import_tkinter(self):
        script = (
            "import sys\n"
            "import unbound_hq\n"
            "import qt_hq\n"
            "import cover_art\n"
            "import video_export\n"
            "import qt_visualizer\n"
            "bad = [name for name in sys.modules if name == 'tkinter' or name.startswith('tkinter.') or name == 'aero']\n"
            "assert not bad, bad\n"
            "print('clean')\n"
        )
        completed = subprocess.run(
            [sys.executable, "-c", script], cwd=__import__("pathlib").Path(__file__).parent,
            capture_output=True, text=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("clean", completed.stdout)

    def test_spec_strips_unused_qt_dlls(self):
        text = (__import__("pathlib").Path(__file__).with_name("hq.spec")).read_text(encoding="utf-8")
        self.assertIn("qt6pdf", text)
        self.assertIn("qt6qml", text)
        self.assertIn("qt6quick", text)
        self.assertIn("virtualkeyboard", text)
        self.assertIn("a.binaries = [item for item in a.binaries if _keep(item)]", text)


if __name__ == "__main__":
    unittest.main()
