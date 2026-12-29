"""Release cover art helpers for Unbound Frequency HQ.

Covers live in the private Supabase bucket `uf-private-covers` and are
referenced by `uf_managed_releases.cover_path`. Display falls back to bundled
artist artwork, then a generated cover. Nothing here publishes artwork.
"""
import hashlib
import pathlib
import uuid

from PIL import Image

import art_kit as aero

COVER_BUCKET = "uf-private-covers"
COVER_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}
MAX_COVER_BYTES = 12 * 1024 * 1024
MIGRATION_HINT = (
    "Cover storage is not available yet. Run supabase/migrations/"
    "20261229_cover_art.sql in the Supabase SQL editor, then sync the library."
)


def cache_dir():
    folder = pathlib.Path.home() / ".unbound-frequency-hq" / "covers"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def cover_content_type(path):
    ext = pathlib.Path(path).suffix.lower()
    if ext not in COVER_TYPES:
        raise ValueError("Cover art must be a JPG or PNG image.")
    return COVER_TYPES[ext]


def inspect_cover(path):
    """Validate a local cover file without uploading it."""
    file = pathlib.Path(path)
    if not file.is_file() or file.stat().st_size < 1:
        raise ValueError("Cover file is missing or empty.")
    if file.stat().st_size > MAX_COVER_BYTES:
        raise ValueError("Cover art must be 12 MB or smaller.")
    content_type = cover_content_type(file)
    with Image.open(file) as img:
        width, height = img.size
        fmt = img.format
        mode = img.mode
        img.verify()
    if fmt not in ("JPEG", "PNG"):
        raise ValueError("Cover art must be a JPG or PNG image.")
    square = width == height
    approved = width == 3000 and height == 3000
    return {
        "width": width,
        "height": height,
        "format": fmt,
        "mode": mode,
        "content_type": content_type,
        "square": square,
        "approved_dimensions": approved,
        "message": (
            "3000 × 3000 dimensions OK" if approved
            else "Not a 3000 × 3000 JPG/PNG — DistroKid usually wants a square 3000 px cover"
        ),
    }


def remote_cover_path(release_id, local_path):
    ext = pathlib.Path(local_path).suffix.lower()
    if ext == ".jpeg":
        ext = ".jpg"
    return f"releases/{release_id}/{uuid.uuid4().hex}{ext}"


def cache_file_for(cover_path):
    digest = hashlib.sha1(str(cover_path).encode("utf-8")).hexdigest()
    suffix = pathlib.Path(str(cover_path)).suffix.lower() or ".img"
    return cache_dir() / (digest + suffix)


def load_cached_image(cover_path):
    path = cache_file_for(cover_path)
    if not path.is_file():
        return None
    try:
        with Image.open(path) as img:
            return img.convert("RGB")
    except OSError:
        return None


def store_cached_bytes(cover_path, data):
    path = cache_file_for(cover_path)
    path.write_bytes(data)
    return load_cached_image(cover_path)


class CoverLibrary:
    """In-memory cover cache keyed by release id, with artist-art fallback."""

    def __init__(self):
        self._images = {}

    def clear(self):
        self._images.clear()

    def remember(self, release_id, image):
        if release_id and image is not None:
            self._images[str(release_id)] = image.convert("RGB")

    def forget(self, release_id):
        self._images.pop(str(release_id), None)

    def resolve(self, release=None, artist=None, title=""):
        release = release or {}
        artist = artist or {}
        cached = self._images.get(str(release.get("id") or ""))
        if cached is not None:
            return cached
        cover_path = release.get("cover_path")
        if cover_path:
            local = load_cached_image(cover_path)
            if local is not None:
                self.remember(release.get("id"), local)
                return local
        return aero.cover_for(artist, title or release.get("title") or artist.get("name"))

    def hydrate_from_disk(self, releases):
        for release in releases or []:
            path = release.get("cover_path")
            if not path:
                continue
            image = load_cached_image(path)
            if image is not None:
                self.remember(release.get("id"), image)
