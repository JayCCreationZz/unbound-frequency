"""Unbound Frequency HQ — Windows desktop client.
Private catalog + TUS uploads into the label's existing Supabase project.
Tokens remain in process memory. No service role or owner password is bundled.
"""
import mimetypes
import os
import pathlib
import threading
import uuid
import webbrowser
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import requests
from tusclient import client as tus_client
from hq_features import HQFeatures

URL = "https://pljvovvcfeacrncdhzev.supabase.co"
PUB = "sb_publishable_zlc0xO4dOu2TKI9jl-WQpw_iwKbuN2n"
PROJECT = "pljvovvcfeacrncdhzev"
BUCKET = "uf-private-masters"
FORMATS = {".wav": "audio/wav", ".flac": "audio/flac", ".mp3": "audio/mpeg", ".aiff": "audio/aiff", ".aif": "audio/aiff", ".m4a": "audio/mp4"}
BG, PANEL, TEXT, DIM, ACCENT = "#0d0912", "#211629", "#f7edf9", "#c1aecb", "#bd7add"


class API:
    BASE = URL
    def __init__(self):
        self.token = ""
        self.refresh_token = ""
        self.user_id = ""
        self.role = ""

    def headers(self):
        return {"apikey": PUB, "Authorization": f"Bearer {self.token or PUB}",
                "Content-Type": "application/json"}

    def request(self, method, endpoint, **kwargs):
        response = requests.request(method, URL + endpoint, headers=self.headers(), timeout=25, **kwargs)
        if response.status_code == 401 and self.refresh_token:
            self.refresh()
            response = requests.request(method, URL + endpoint, headers=self.headers(), timeout=25, **kwargs)
        if not response.ok:
            try:
                data = response.json()
                reason = data.get("msg") or data.get("message") or data.get("error_description") or data.get("error")
            except ValueError:
                reason = response.text[:180]
            raise RuntimeError(f"Service error {response.status_code}: {reason}")
        return response.json() if response.content else {}

    def refresh(self):
        self.status.set("Synchronising artists, releases, masters and HQ operations…")
        def load():
            roster = self.api.list(
                "uf_managed_artists", "*", {"order": "name.asc"})
            releases = self.api.list(
                "uf_managed_releases", "*", {"order": "title.asc"})
            tracks = self.api.list(
                "uf_master_tracks", "*", {"order": "created_at.desc"})
            applications, tasks = self.refresh_feature_data()
            return roster, releases, tracks, applications, tasks
        self.run_job(load, self._apply_catalogue)

    def _apply_catalogue(self, data):
        self.artists, self.releases, self.tracks = data[:3]
        self.apply_feature_data(data[3:])
        self.artist_box["values"] = [a["name"] for a in self.artists]
        if self.artists and self.artist_var.get() not in self.artist_box["values"]:
            self.artist_box.current(0)
        self.update_releases()

    def update_releases(self):
        artist = next((a for a in self.artists if a["name"] == self.artist_var.get()), None)
        options = ["Unassigned"] + [r["title"] for r in self.releases if artist and r["artist_id"] == artist["id"]]
        self.release_box["values"] = options
        self.release_box.current(0)



if __name__ == "__main__":
    HQ().mainloop()
