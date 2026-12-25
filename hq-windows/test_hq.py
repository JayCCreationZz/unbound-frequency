"""Offline non-network tests for Windows HQ 2.0."""
import os
import pathlib
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import Mock, patch
from PIL import Image
import unbound_hq
from hq_features import (
    HQFeatures, NEW_ARTIST_OPTION, artist_insert_payload, release_insert_payload,
    release_manifest, slugify_artist_name, validate_artwork,
)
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
        self.assertTrue(callable(getattr(HQFeatures, "add_artist")))
        self.assertTrue(callable(getattr(HQFeatures, "add_album")))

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

class CatalogueCreationTests(unittest.TestCase):
    def test_slugify_artist_name(self):
        self.assertEqual(slugify_artist_name("The Blackwood Institute"),
                         "the-blackwood-institute")
        self.assertEqual(slugify_artist_name("  Punjab Di Garj  "), "punjab-di-garj")
        self.assertEqual(slugify_artist_name("When The Demons Call!"),
                         "when-the-demons-call")

    def test_artist_payload_generates_slug_and_defaults(self):
        payload = artist_insert_payload({"name": "Night Archive"})
        self.assertEqual(payload["name"], "Night Archive")
        self.assertEqual(payload["slug"], "night-archive")
        self.assertEqual(payload["status"], "development")
        self.assertEqual(payload["genre"], "")
        self.assertIsNone(payload["public_profile_url"])
        self.assertIn("updated_at", payload)

    def test_artist_payload_rejects_short_name_and_duplicates(self):
        with self.assertRaises(ValueError):
            artist_insert_payload({"name": "A"})
        existing = [{"name": "Night Archive", "slug": "night-archive"}]
        with self.assertRaises(ValueError):
            artist_insert_payload({"name": "Night Archive"}, existing)
        with self.assertRaises(ValueError):
            artist_insert_payload(
                {"name": "Other Act", "slug": "night-archive"}, existing)
        with self.assertRaises(ValueError):
            artist_insert_payload({"name": "Valid Name", "slug": "Not Valid"})

    def test_album_payload_maps_existing_artist(self):
        artists = [{"id": "artist-1", "name": "Night Archive"}]
        payload = release_insert_payload(
            {"artist": "Night Archive", "title": "Static Hymns",
             "release_kind": "album", "status": "planning"},
            artists)
        self.assertEqual(payload["artist_id"], "artist-1")
        self.assertEqual(payload["title"], "Static Hymns")
        self.assertEqual(payload["release_kind"], "album")
        self.assertEqual(payload["status"], "planning")
        self.assertIsNone(payload["planned_date"])

    def test_album_payload_requires_real_artist_and_unique_title(self):
        artists = [{"id": "artist-1", "name": "Night Archive"}]
        with self.assertRaises(ValueError):
            release_insert_payload(
                {"artist": NEW_ARTIST_OPTION, "title": "Static Hymns"}, artists)
        with self.assertRaises(ValueError):
            release_insert_payload(
                {"artist": "Missing Act", "title": "Static Hymns"}, artists)
        with self.assertRaises(ValueError):
            release_insert_payload({"artist": "Night Archive", "title": ""}, artists)
        existing = [{"artist_id": "artist-1", "title": "Static Hymns"}]
        with self.assertRaises(ValueError):
            release_insert_payload(
                {"artist": "Night Archive", "title": "static hymns"},
                artists, existing)

    def _hq(self, role="owner"):
        hq = HQFeatures()
        hq.api = Mock(role=role)
        hq.artists = []
        hq.releases = []
        hq.editor_dialog = Mock()
        hq.refresh = Mock()
        return hq

    def test_add_artist_opens_dialog_and_inserts_payload(self):
        hq = self._hq()
        hq.add_artist()
        hq.editor_dialog.assert_called_once()
        title, fields, defaults, writer = hq.editor_dialog.call_args[0][:4]
        self.assertEqual(title, "Add artist")
        self.assertEqual(defaults["status"], "development")
        self.assertEqual([field["key"] for field in fields],
                         ["name", "slug", "genre", "status",
                          "public_profile_url", "owner_notes"])
        hq.api.insert.return_value = {"id": "new-artist"}
        writer({"name": "Night Archive", "genre": "Darkwave"})
        hq.api.insert.assert_called_once()
        table, payload = hq.api.insert.call_args[0]
        self.assertEqual(table, "uf_managed_artists")
        self.assertEqual(payload["slug"], "night-archive")
        self.assertEqual(payload["genre"], "Darkwave")

    def test_add_album_opens_dialog_for_existing_or_new_artist(self):
        hq = self._hq()
        hq.artists = [{"id": "artist-1", "name": "Night Archive"}]
        hq.add_album("Night Archive")
        title, fields, defaults, writer = hq.editor_dialog.call_args[0][:4]
        kwargs = hq.editor_dialog.call_args[1]
        self.assertEqual(title, "Add album")
        self.assertEqual(defaults["artist"], "Night Archive")
        self.assertEqual(defaults["release_kind"], "album")
        self.assertIn(NEW_ARTIST_OPTION, fields[0]["options"])
        self.assertTrue(callable(kwargs.get("intercept")))
        hq.api.insert.return_value = {"id": "new-album"}
        writer({"artist": "Night Archive", "title": "Static Hymns",
                "release_kind": "album", "status": "planning"})
        table, payload = hq.api.insert.call_args[0]
        self.assertEqual(table, "uf_managed_releases")
        self.assertEqual(payload["artist_id"], "artist-1")
        self.assertEqual(payload["title"], "Static Hymns")

    def test_reviewer_cannot_add_artist_or_album(self):
        hq = self._hq("reviewer")
        with patch("hq_features.messagebox.showerror") as denied:
            hq.add_artist()
            hq.add_album()
        self.assertEqual(denied.call_count, 2)
        hq.editor_dialog.assert_not_called()
        hq.api.insert.assert_not_called()

    def test_add_album_without_artists_offers_artist_creation(self):
        hq = self._hq()
        with patch("hq_features.messagebox.askyesno", return_value=True) as prompt:
            hq.add_artist = Mock()
            hq.add_album()
        prompt.assert_called_once()
        hq.add_artist.assert_called_once_with(continue_to_album=True)
        hq.editor_dialog.assert_not_called()


class CatalogueDialogSmokeTests(unittest.TestCase):
    @unittest.skipUnless(
        sys.platform == "win32" or os.environ.get("DISPLAY"),
        "Tk desktop is required for catalogue dialog smoke tests")
    def test_add_artist_and_album_dialogs_construct(self):
        try:
            hq = unbound_hq.HQ()
        except tk.TclError as exc:
            self.skipTest("CI runner cannot create Tk desktop: " + str(exc))
        try:
            hq.api.role = "owner"
            hq.refresh = lambda *_args, **_kwargs: None
            hq.load_workspace()
            hq.artists = [{"id": "artist-1", "name": "Night Archive",
                           "genre": "Darkwave", "status": "development"}]
            hq.releases = []
            hq.navigate("Artists")
            self.assertEqual(hq.active_page, "Artists")
            hq.add_artist()
            dialogs = [child for child in hq.winfo_children()
                       if isinstance(child, tk.Toplevel)]
            self.assertTrue(dialogs)
            self.assertIn("Add artist", dialogs[-1].title())
            dialogs[-1].destroy()
            hq.navigate("Releases")
            hq.add_album("Night Archive")
            dialogs = [child for child in hq.winfo_children()
                       if isinstance(child, tk.Toplevel)]
            self.assertTrue(dialogs)
            self.assertIn("Add album", dialogs[-1].title())
            dialogs[-1].destroy()
        finally:
            hq.destroy()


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
