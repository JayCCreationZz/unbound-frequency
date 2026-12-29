"""Catalogue validation shared by the Tk 2.6 client and the Qt 3.0 client."""
import datetime
import re

from PIL import Image

STATUS = ("planning", "recording", "mixing", "submitted", "scheduled", "released", "on_hold")
REVIEW = ("received", "listening", "shortlisted", "accepted", "declined", "closed")
PRIORITY = ("low", "normal", "high")
TASK_STATUS = ("todo", "in_progress", "blocked", "done")
APPROVAL = ("draft", "review", "approved", "rejected")
KINDS = ("single", "ep", "album", "other")
ARTIST_STATUSES = ("official", "development", "archived")
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
NEW_ARTIST_OPTION = "＋  Add a new artist…"


def validate_artwork(path):
    """Validate locally, without uploading or changing the approved artwork."""
    with Image.open(path) as img:
        width, height = img.size
        fmt = img.format
        mode = img.mode
    valid = width == 3000 and height == 3000 and fmt in ("JPEG", "PNG")
    return {
        "width": width, "height": height, "format": fmt, "mode": mode,
        "approved_dimensions": valid,
        "message": ("3000 × 3000 dimensions OK" if valid
                    else "Not a 3000 × 3000 JPG/PNG — check distributor requirements"),
    }


def slugify_artist_name(name):
    text = re.sub(r"[^a-z0-9]+", "-", str(name or "").strip().lower())
    return text.strip("-")[:120].strip("-")


def _utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def artist_insert_payload(data, existing_artists=None):
    name = str(data.get("name") or "").strip()
    slug = str(data.get("slug") or "").strip().lower() or slugify_artist_name(name)
    genre = str(data.get("genre") or "").strip()
    status = str(data.get("status") or "development").strip() or "development"
    notes = str(data.get("owner_notes") or "").strip()
    url = str(data.get("public_profile_url") or "").strip() or None
    if not 2 <= len(name) <= 200:
        raise ValueError("Artist name must be 2–200 characters.")
    if not 2 <= len(slug) <= 120 or not SLUG_PATTERN.match(slug):
        raise ValueError(
            "Artist slug must be 2–120 characters of lowercase letters, numbers or hyphens.")
    if status not in ARTIST_STATUSES:
        raise ValueError("Choose a valid artist status.")
    if url and not url.startswith("https://"):
        raise ValueError("Public profile URL must use HTTPS.")
    existing = existing_artists or []
    if any(str(artist.get("slug") or "").lower() == slug for artist in existing):
        raise ValueError("An artist with this slug already exists.")
    if any(str(artist.get("name") or "").strip().lower() == name.lower()
           for artist in existing):
        raise ValueError("An artist with this name already exists.")
    return {
        "slug": slug, "name": name, "genre": genre, "status": status,
        "owner_notes": notes, "public_profile_url": url, "updated_at": _utc_now(),
    }


def release_insert_payload(data, artists, existing_releases=None):
    artist_name = str(data.get("artist") or "").strip()
    if not artist_name or artist_name == NEW_ARTIST_OPTION:
        raise ValueError("Choose an existing artist, or add a new artist first.")
    artist = next((item for item in artists if item.get("name") == artist_name), None)
    if artist is None:
        raise ValueError("Choose an existing artist, or add a new artist first.")
    title = str(data.get("title") or "").strip()
    if not 1 <= len(title) <= 240:
        raise ValueError("Album title must be 1–240 characters.")
    kind = str(data.get("release_kind") or "album").strip() or "album"
    if kind not in KINDS:
        raise ValueError("Choose a valid release type.")
    status = str(data.get("status") or "planning").strip() or "planning"
    if status not in STATUS:
        raise ValueError("Choose a valid production stage.")
    planned = data.get("planned_date") or None
    if planned == "":
        planned = None
    if planned:
        datetime.date.fromisoformat(str(planned))
    distributor = str(data.get("distributor") or "").strip()
    url = str(data.get("distribution_url") or "").strip() or None
    notes = str(data.get("private_notes") or "").strip()
    if url and not url.startswith("https://"):
        raise ValueError("Streaming URL must use HTTPS.")
    existing = existing_releases or []
    if any(item.get("artist_id") == artist["id"]
           and str(item.get("title") or "").strip().lower() == title.lower()
           for item in existing):
        raise ValueError("This artist already has an album or release with that title.")
    return {
        "artist_id": artist["id"], "title": title, "release_kind": kind,
        "status": status, "planned_date": planned, "distributor": distributor,
        "distribution_url": url, "private_notes": notes, "updated_at": _utc_now(),
    }


def release_manifest(artist, release, tracks):
    return {
        "label": "Unbound Frequency",
        "artist": artist["name"],
        "release": release["title"],
        "kind": release.get("release_kind") or "other",
        "planned_date": release.get("planned_date") or None,
        "status": release.get("status", "planning"),
        "tracklist": [
            {"title": t["title"], "approved": t.get("approval") == "approved",
             "original_filename": t.get("original_filename", "")}
            for t in tracks
        ],
        "note": "Preparation only — not sent to DistroKid, not published to the website.",
    }
