"""Offline updater tests; never make GitHub HTTP requests during CI."""
import unittest
from unittest.mock import Mock

from updater import (
    ARTIFACT_NAME, compare_builds, latest_available_build, validate_sha,
)

SHA_OLD = "1" * 40
SHA_NEW = "2" * 40


class UpdateTests(unittest.TestCase):
    def test_compare_builds(self):
        release = {"sha": SHA_NEW}
        self.assertEqual(compare_builds(SHA_NEW, release), "current")
        self.assertEqual(compare_builds(SHA_OLD, release), "update_available")
        self.assertEqual(compare_builds("", release), "unknown")
        self.assertEqual(compare_builds("", None), "unavailable")
        self.assertFalse(validate_sha("../path"))

    def test_successful_artifact_picked_from_latest_valid_run(self):
        session = Mock()
        runs_response = Mock()
        runs_response.json.return_value = {"workflow_runs": [
            {"id": 123, "status": "completed", "conclusion": "success",
             "head_sha": SHA_NEW, "created_at": "2026-12-21T12:00:00Z"},
        ]}
        artifact_response = Mock()
        artifact_response.json.return_value = {"artifacts": [
            {"name": ARTIFACT_NAME, "expired": False,
             "digest": "sha256:" + "f" * 64}
        ]}
        session.get.side_effect = [runs_response, artifact_response]
        release = latest_available_build(session)
        self.assertEqual(release["sha"], SHA_NEW)
        self.assertEqual(release["run_id"], 123)
        self.assertEqual(
            release["url"],
            "https://github.com/JayCCreationZz/unbound-frequency/actions/runs/123")
        self.assertEqual(session.get.call_count, 2)

    def test_expired_build_is_skipped(self):
        session = Mock()
        listing = Mock()
        listing.json.return_value = {"workflow_runs": [
            {"id": 1, "status": "completed", "conclusion": "success",
             "head_sha": SHA_NEW, "created_at": "2026-12-21T12:00:00Z"},
            {"id": 2, "status": "completed", "conclusion": "success",
             "head_sha": SHA_OLD, "created_at": "2026-12-20T12:00:00Z"},
        ]}
        expired = Mock()
        expired.json.return_value = {"artifacts": [
            {"name": ARTIFACT_NAME, "expired": True}
        ]}
        valid = Mock()
        valid.json.return_value = {"artifacts": [
            {"name": ARTIFACT_NAME, "expired": False}
        ]}
        session.get.side_effect = [listing, expired, valid]
        self.assertEqual(latest_available_build(session)["sha"], SHA_OLD)

    def test_unavailable_when_no_artifacts(self):
        session = Mock()
        reply = Mock()
        reply.json.return_value = {"workflow_runs": []}
        session.get.return_value = reply
        self.assertIsNone(latest_available_build(session))


if __name__ == "__main__":
    unittest.main()
