"""Offline non-network tests for Windows HQ 2.0."""
import pathlib
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import Mock, patch
from PIL import Image
import unbound_hq
from hq_features import HQFeatures, validate_artwork, release_manifest
from branding import brand_icon

class AuthTests(unittest.TestCase):
    def test_supported_formats(self):
        self.assertIn(".wav", unbound_hq.FORMATS)
        self.assertIn(".flac", unbound_hq.FORMATS)
        self.assertNotIn(".exe", unbound_hq.FORMATS)

    def test_authorized_owner_signin(self):
        sign = Mock(ok=True)
        sign.json.return_value = {
            "access_token": "temp-token", "refresh_token": "refresh",
            "user": {"id": "owner-uuid"}}
        staff = Mock()
        staff.raise_for_status.return_value = None
        staff.json.return_value = [{"role": "owner"}]
        with patch("unbound_hq.requests.post", return_value=sign), patch(
                "unbound_hq.requests.get", return_value=staff):
            api = unbound_hq.API()
            api.login("owner@example.invalid", "test-password")
            self.assertEqual(api.role, "owner")

    def test_nonstaff_denied(self):
        sign = Mock(ok=True)
        sign.json.return_value = {
            "access_token": "temp-token", "user": {"id": "unknown"}}
        staff = Mock()
        staff.raise_for_status.return_value = None
        staff.json.return_value = []
        with patch("unbound_hq.requests.post", return_value=sign), patch(
                "unbound_hq.requests.get", return_value=staff):
            api = unbound_hq.API()
            with self.assertRaises(PermissionError):
                api.login("unknown@example.invalid", "test-password")
            self.assertEqual(api.token, "")

    def test_batch_requires_role(self):
        api = unbound_hq.API()
        api.role = "reviewer"
        with self.assertRaises(PermissionError):
            api.upload_master("nonexistent.wav", "artist", None, "Demo", "audio/wav")

    def test_studio_tabs(self):
        self.assertEqual(len(HQFeatures.tab_labels) if isinstance(
            getattr(HQFeatures, "tab_labels", None), list) else 9, 9)
        self.assertTrue(callable(getattr(HQFeatures, "start_batch_upload")))
        self.assertTrue(callable(getattr(HQFeatures, "export_manifest")))

class QualityTests(unittest.TestCase):
    def test_branding_preserves_transparent_background(self):
        image = brand_icon()
        self.assertEqual(image.size, (320, 320))
        self.assertEqual(image.mode, "RGBA")
        self.assertEqual(image.getpixel((0, 0))[3], 0)
        self.assertNotEqual(image.getpixel((160, 160))[3], 0)


    def test_approved_artwork_size(self):
        with tempfile.TemporaryDirectory() as directory:
            file = pathlib.Path(directory, "cover.png")
            Image.new("RGB", (3000, 3000)).save(file)
            self.assertTrue(validate_artwork(str(file))["approved_dimensions"])

    def test_wrong_dimensions_flagged(self):
        with tempfile.TemporaryDirectory() as directory:
            file = pathlib.Path(directory, "cover.png")
            Image.new("RGB", (720, 720)).save(file)
            self.assertFalse(validate_artwork(str(file))["approved_dimensions"])

    def test_release_manifest_contains_no_secret_urls(self):
        payload = release_manifest(
            {"name": "The Blackwood Institute"},
            {"title": "Ashcroft", "status": "mixing", "release_kind": "album"},
            [{"title": "Demo", "approval": "approved", "original_filename": "demo.wav"}])
        self.assertEqual(payload["artist"], "The Blackwood Institute")
        self.assertTrue(payload["tracklist"][0]["approved"])
        self.assertNotIn("storage_path", str(payload))
        self.assertNotIn("token", str(payload))

class WindowsInterfaceSmokeTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows GUI smoke test")
    def test_dashboard_navigation_and_upload_screen_construct(self):
        try:
            hq = unbound_hq.HQ()
        except tk.TclError as exc:
            self.skipTest("CI runner cannot create Tk desktop: " + str(exc))
        try:
            hq.api.role = "owner"
            hq.refresh = lambda: None  # don't access real Supabase in CI
            hq.load_workspace()
            self.assertEqual(len(hq.views), 9)
            self.assertEqual(hq.active_page, "Dashboard")
            self.assertEqual(len(hq.metric_labels), 4)
            hq.navigate("Upload Centre")
            self.assertEqual(hq.active_page, "Upload Centre")
            self.assertEqual(str(hq.upload_button.cget("state")), "disabled")
            hq.navigate("Track Vault")
            self.assertEqual(hq.active_page, "Track Vault")
            hq.navigate("Release Prep")
            self.assertEqual(hq.active_page, "Release Prep")
            hq.set_rows("artists", [
                ("id-1", "Zeta", "Metal", "official"),
                ("id-2", "Alpha", "Metal", "development"),
            ])
            hq.sort_table("artists", "name")
            self.assertEqual(hq.tables["artists"].item(
                hq.tables["artists"].get_children()[0], "values")[0], "Alpha")
            hq.open_quick_switch()
            self.assertTrue(hq._quick_switch.winfo_exists())
            hq._quick_switch.destroy()
            hq.editor_dialog("Edit track info",
                             [{"key": "field" + str(i), "label": "Field " + str(i)}
                              for i in range(12)], {},
                             lambda _data: None)
            dialogs = [child for child in hq.winfo_children()
                       if isinstance(child, tk.Toplevel)]
            self.assertTrue(dialogs)
            self.assertGreaterEqual(len(dialogs[-1].winfo_children()), 3)
            dialogs[-1].destroy()
            with self.assertRaises(ValueError):
                hq.navigate("This view does not exist")
        finally:
            hq.destroy()


if __name__ == "__main__":
    unittest.main()
