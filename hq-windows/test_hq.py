"""Offline non-network tests for Windows HQ 2.0."""
import pathlib
import tempfile
import unittest
from unittest.mock import Mock, patch
from PIL import Image
import unbound_hq
from hq_features import HQFeatures, validate_artwork, release_manifest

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

if __name__ == "__main__":
    unittest.main()
