"""Unbound Frequency HQ launcher.

HQ 3.0 starts the PySide6 studio. The Supabase API remains in hq_backend so
existing tests and the private-masters workflow stay unchanged.
"""
from hq_backend import API, BUCKET, FORMATS, PROJECT, PUB, URL
from hq_catalog import (  # re-exported for older imports
    artist_insert_payload, release_insert_payload, release_manifest,
    slugify_artist_name, validate_artwork,
)

# Compatibility for tests that patch unbound_hq.requests during login.
import requests  # noqa: F401
from hq_backend import requests as _backend_requests  # noqa: F401


def _sync_request_patch():
    """Keep AuthTests patches on unbound_hq.requests effective for API.login."""
    import hq_backend
    hq_backend.requests = requests


class HQ:
    """Qt studio window. Constructed by tests and the launcher."""

    def __new__(cls, *args, **kwargs):
        _sync_request_patch()
        from qt_hq import HQ as QtHQ
        return QtHQ(*args, **kwargs)


def main():
    _sync_request_patch()
    from qt_hq import run
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
