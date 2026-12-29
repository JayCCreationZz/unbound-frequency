"""Supabase backend for Unbound Frequency HQ.

UI-independent: authentication, catalogue reads/writes, private master uploads
and cover storage. Row Level Security remains authoritative.
"""
import pathlib
import uuid

import requests
from tusclient import client as tus_client

from cover_art import (
    COVER_BUCKET, MIGRATION_HINT, inspect_cover, remote_cover_path,
)

URL = "https://pljvovvcfeacrncdhzev.supabase.co"
PUB = "sb_publishable_zlc0xO4dOu2TKI9jl-WQpw_iwKbuN2n"
PROJECT = "pljvovvcfeacrncdhzev"
BUCKET = "uf-private-masters"
FORMATS = {
    ".wav": "audio/wav", ".flac": "audio/flac", ".mp3": "audio/mpeg",
    ".aiff": "audio/aiff", ".aif": "audio/aiff", ".m4a": "audio/mp4",
}
STATS_MIGRATION_HINT = (
    "Artist stats storage is not available yet. Run supabase/migrations/"
    "20261229_distrokid_stats.sql in the Supabase SQL editor, then import again."
)


class API:
    BASE = URL

    def __init__(self):
        self.token = ""
        self.refresh_token = ""
        self.user_id = ""
        self.role = ""

    def headers(self):
        return {
            "apikey": PUB,
            "Authorization": "Bearer " + (self.token or PUB),
            "Content-Type": "application/json",
        }

    def request(self, method, endpoint, **kwargs):
        response = requests.request(
            method, URL + endpoint, headers=self.headers(), timeout=30, **kwargs)
        if response.status_code == 401 and self.refresh_token:
            self.refresh()
            response = requests.request(
                method, URL + endpoint, headers=self.headers(), timeout=30, **kwargs)
        if not response.ok:
            try:
                detail = response.json()
                reason = (detail.get("msg") or detail.get("message")
                          or detail.get("error_description")
                          or detail.get("error") or "Request rejected")
            except ValueError:
                reason = response.text[:200]
            raise RuntimeError(f"Service error {response.status_code}: {reason}")
        return response.json() if response.content else {}

    def refresh(self):
        r = requests.post(
            URL + "/auth/v1/token?grant_type=refresh_token",
            headers={"apikey": PUB, "Content-Type": "application/json"},
            json={"refresh_token": self.refresh_token}, timeout=30)
        r.raise_for_status()
        session = r.json()
        self.token = session["access_token"]
        self.refresh_token = session.get("refresh_token", self.refresh_token)

    def login(self, email, password):
        r = requests.post(
            URL + "/auth/v1/token?grant_type=password",
            headers={"apikey": PUB, "Content-Type": "application/json"},
            json={"email": email, "password": password}, timeout=30)
        if not r.ok:
            raise RuntimeError(
                "Sign-in rejected. Check your email/password and the Supabase account.")
        session = r.json()
        token = session["access_token"]
        uid = session["user"]["id"]
        staff = requests.get(
            URL + "/rest/v1/uf_staff",
            headers={"apikey": PUB, "Authorization": "Bearer " + token},
            params={"select": "role", "user_id": "eq." + uid}, timeout=30)
        staff.raise_for_status()
        roles = staff.json()
        if not roles:
            raise PermissionError(
                "This account is not authorised for Unbound Frequency HQ.")
        self.token = token
        self.refresh_token = session.get("refresh_token", "")
        self.user_id = uid
        self.role = roles[0]["role"]

    def list(self, table, fields="*", params=None):
        query = {"select": fields, "limit": "500"}
        query.update(params or {})
        return self.request("GET", "/rest/v1/" + table, params=query)

    def list_all(self, table, fields="*", params=None, page_size=1000, max_rows=80000):
        """Page through a private table. Used for DistroKid earnings history."""
        rows = []
        offset = 0
        base = dict(params or {})
        while offset < max_rows:
            query = {"select": fields, "limit": str(page_size), "offset": str(offset)}
            query.update(base)
            chunk = self.request("GET", "/rest/v1/" + table, params=query)
            if not chunk:
                break
            rows.extend(chunk)
            if len(chunk) < page_size:
                break
            offset += page_size
        return rows

    def insert(self, table, payload):
        return self.request("POST", "/rest/v1/" + table, json=payload)

    def insert_many(self, table, rows, chunk=200):
        saved = []
        for start in range(0, len(rows), chunk):
            batch = rows[start:start + chunk]
            headers = self.headers()
            headers["Prefer"] = "resolution=ignore-duplicates,return=minimal"
            response = requests.post(
                URL + "/rest/v1/" + table, headers=headers, json=batch, timeout=60)
            if response.status_code == 401 and self.refresh_token:
                self.refresh()
                headers = self.headers()
                headers["Prefer"] = "resolution=ignore-duplicates,return=minimal"
                response = requests.post(
                    URL + "/rest/v1/" + table, headers=headers, json=batch, timeout=60)
            if response.status_code in (404, 400) and table == "uf_distrokid_earnings":
                raise RuntimeError(STATS_MIGRATION_HINT + " " + (response.text or "")[:180])
            if not response.ok:
                raise RuntimeError(
                    f"Service error {response.status_code}: {response.text[:200]}")
            saved.extend(batch)
        return saved

    def update(self, table, record_id, payload):
        return self.request(
            "PATCH", "/rest/v1/" + table,
            params={"id": "eq." + str(record_id)}, json=payload)

    def upload_master(self, local_path, artist_id, release_id, title, content_type):
        if self.role not in ("owner", "editor"):
            raise PermissionError("Only Owner and Editor may upload masters.")
        file = pathlib.Path(local_path)
        ext = file.suffix.lower()
        if ext not in FORMATS:
            raise ValueError("Unsupported audio format.")
        if not file.is_file() or file.stat().st_size < 1:
            raise ValueError("Audio file is missing or empty.")
        if not 1 <= len(title) <= 250:
            raise ValueError("Track title must be 1–250 characters.")
        remote = f"tracks/{artist_id}/{uuid.uuid4().hex}{ext}"
        tus = tus_client.TusClient(
            f"https://{PROJECT}.storage.supabase.co/storage/v1/upload/resumable",
            headers={"Authorization": "Bearer " + self.token, "apikey": PUB},
        )
        with file.open("rb") as stream:
            upload = tus.uploader(
                file_stream=stream, chunk_size=6 * 1024 * 1024,
                metadata={
                    "bucketName": BUCKET, "objectName": remote,
                    "contentType": content_type, "cacheControl": "0",
                })
            upload.upload()
        payload = {
            "artist_id": artist_id, "release_id": release_id,
            "title": title, "storage_path": remote,
            "original_filename": file.name, "mime_type": content_type,
            "file_size": file.stat().st_size, "approval": "draft",
        }
        try:
            return self.insert("uf_master_tracks", payload)
        except Exception as exc:
            raise RuntimeError(
                "Private audio uploaded but track metadata registration failed. "
                "An owner may need to reconcile the orphaned private file. "
                + str(exc)) from exc

    def sign_audio(self, path):
        escaped = requests.utils.quote(path, safe="/")
        r = self.request(
            "POST", f"/storage/v1/object/sign/{BUCKET}/{escaped}",
            json={"expiresIn": 120})
        return r["signedURL"]

    def sign_cover(self, path, expires=300):
        escaped = requests.utils.quote(path, safe="/")
        r = self.request(
            "POST", f"/storage/v1/object/sign/{COVER_BUCKET}/{escaped}",
            json={"expiresIn": expires})
        return r["signedURL"]

    def upload_cover(self, local_path, release_id, previous_path=None):
        if self.role not in ("owner", "editor"):
            raise PermissionError("Only Owner and Editor may upload cover art.")
        info = inspect_cover(local_path)
        remote = remote_cover_path(release_id, local_path)
        file = pathlib.Path(local_path)
        headers = {
            "apikey": PUB,
            "Authorization": "Bearer " + self.token,
            "Content-Type": info["content_type"],
            "x-upsert": "true",
        }
        try:
            response = requests.post(
                URL + f"/storage/v1/object/{COVER_BUCKET}/{remote}",
                headers=headers, data=file.read_bytes(), timeout=60)
        except requests.RequestException as exc:
            raise RuntimeError("Cover upload failed: " + str(exc)) from exc
        if response.status_code in (400, 404) and "Bucket not found" in (response.text or ""):
            raise RuntimeError(MIGRATION_HINT)
        if not response.ok:
            raise RuntimeError(
                f"Cover upload rejected ({response.status_code}): {response.text[:200]}")
        try:
            self.update("uf_managed_releases", release_id, {"cover_path": remote})
        except Exception as exc:
            raise RuntimeError(MIGRATION_HINT + " " + str(exc)) from exc
        if previous_path and previous_path != remote:
            try:
                escaped = requests.utils.quote(previous_path, safe="/")
                requests.delete(
                    URL + f"/storage/v1/object/{COVER_BUCKET}/{escaped}",
                    headers={"apikey": PUB, "Authorization": "Bearer " + self.token},
                    timeout=30)
            except requests.RequestException:
                pass
        return remote, info
