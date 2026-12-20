"""Offline tests for Unbound Frequency HQ authentication and configuration.
Network calls are mocked; no private data or files are uploaded.
"""
import unittest
from unittest.mock import patch, Mock
import unbound_hq


class AuthTests(unittest.TestCase):
    def test_supported_audio_formats(self):
        self.assertTrue({".wav", ".flac", ".mp3"}.issubset(unbound_hq.FORMATS))
        self.assertNotIn(".exe", unbound_hq.FORMATS)

    def test_successful_owner_auth(self):
        sign = Mock(ok=True)
        sign.json.return_value = {
            "access_token": "temporary-test-token", "refresh_token": "test-refresh",
            "user": {"id": "test-user-identifier"}}
        staff = Mock()
        staff.raise_for_status.return_value = None
        staff.json.return_value = [{"role": "owner"}]
        with patch("unbound_hq.requests.post", return_value=sign) as post, patch("unbound_hq.requests.get", return_value=staff) as get:
            api = unbound_hq.API()
            api.login("owner@example.invalid", "unused-password")
            self.assertEqual(api.role, "owner")
            self.assertEqual(api.headers()["Authorization"], "Bearer temporary-test-token")
            self.assertIn("/auth/v1/token?grant_type=password", post.call_args.args[0])
            self.assertIn("uf_staff", get.call_args.args[0])

    def test_unlisted_staff_cannot_log_in(self):
        sign = Mock(ok=True)
        sign.json.return_value = {"access_token": "test-token", "user": {"id": "not-staff"}}
        staff = Mock()
        staff.raise_for_status.return_value = None
        staff.json.return_value = []
        with patch("unbound_hq.requests.post", return_value=sign), patch("unbound_hq.requests.get", return_value=staff):
            api = unbound_hq.API()
            with self.assertRaises(PermissionError):
                api.login("unknown@example.invalid", "unused-password")
            self.assertFalse(api.token)
            self.assertFalse(api.role)


if __name__ == "__main__":
    unittest.main()
