"""Feature-rich Windows HQ panels backed by the existing private Supabase database.

No distribution actions are performed by this module. Supabase RLS remains authoritative.
All private master audio stays in the private bucket. Exports are local, user initiated.
"""
import csv
import datetime
import json
import pathlib
import re
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

from PIL import Image
from wav_visualizer import VisualizerWindow, MAX_PRIVATE_DOWNLOAD
import requests
import tempfile
import shutil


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
    """Build a URL-safe artist slug from a display name."""
    text = re.sub(r"[^a-z0-9]+", "-", str(name or "").strip().lower())
    return text.strip("-")[:120].strip("-")


def _utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def artist_insert_payload(data, existing_artists=None):
    """Validate and normalise a manually entered artist for uf_managed_artists."""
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
        "slug": slug,
        "name": name,
        "genre": genre,
        "status": status,
        "owner_notes": notes,
        "public_profile_url": url,
        "updated_at": _utc_now(),
    }


def release_insert_payload(data, artists, existing_releases=None):
    """Validate and normalise a manually entered album/release for uf_managed_releases."""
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
        "artist_id": artist["id"],
        "title": title,
        "release_kind": kind,
        "status": status,
        "planned_date": planned,
        "distributor": distributor,
        "distribution_url": url,
        "private_notes": notes,
        "updated_at": _utc_now(),
    }


def release_manifest(artist, release, tracks):
    """Only minimal, non-secret metadata for local distribution preparation."""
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


class HQFeatures:
    """UI mixin for HQ: calls host methods run_job, label, button, api and refresh."""

    def init_feature_views(self, content):
        """Persistent sidebar instead of cramped nine-tab horizontal navigation."""
        self.views = {}
        self.tables = {}
        self.searches = {}
        self.applications = []
        self.tasks = []
        self.nav_buttons = {}
        self.active_page = None
        self.tab_labels = [
            ("Dashboard", self.build_dashboard),
            ("Upload Centre", self.build_upload),
            ("Track Vault", self.build_track_vault),
            ("Artists", self.build_artists),
            ("Releases", self.build_releases),
            ("Applications", self.build_applications),
            ("Tasks", self.build_tasks),
            ("Release Prep", self.build_release_prep),
            ("Artwork QA", self.build_artwork_qa),
        ]
        self.label(self.sidebar, "CONTROL ROOM", 11, True, "#b395c5").pack(
            fill="x", padx=12, pady=(10, 14))
        for ix, (name, build) in enumerate(self.tab_labels, start=1):
            panel = tk.Frame(content, bg="#0d0912")
            self.views[name] = panel
            build(panel)
            btn = tk.Button(
                self.sidebar, text=f"{ix:02d}    {name}",
                command=lambda page=name: self.navigate(page),
                bg="#16101e", fg="#cfc0d7", bd=0, relief="flat",
                activebackground="#3c254d", activeforeground="white",
                anchor="w", padx=14, pady=9, cursor="hand2",
                font=("Segoe UI", 10, "bold"), takefocus=True,
                highlightthickness=1, highlightbackground="#16101e")
            btn.pack(fill="x", pady=2)
            self.nav_buttons[name] = btn
            self.bind_all(f"<Control-Key-{ix}>",
                          lambda _event, page=name: self.navigate(page))
        self.label(self.sidebar, "RELEASE FLOW", 10, True, "#bd96ce").pack(
            fill="x", padx=12, pady=(17, 6))
        flow = "IMPORT  →  REVIEW  →  APPROVE\nPREPARE  →  DISTRIBUTE"
        tk.Label(self.sidebar, text=flow, bg="#201629", fg="#bcaaca",
                 justify="left", anchor="nw", padx=12, pady=10,
                 wraplength=195, font=("Segoe UI", 9, "bold")).pack(fill="x")
        self.label(self.sidebar, "Ctrl+1–9  ·  Quick navigation", 9,
                   color="#9683a5").pack(side="bottom", fill="x", padx=10, pady=8)
        self.navigate("Dashboard")

    def navigate(self, page):
        """Show exactly one workspace page and keep the sidebar in sync."""
        if page not in self.views:
            raise ValueError(f"Unknown HQ section: {page}")
        for name, view in self.views.items():
            view.pack_forget()
            selected = name == page
            button = self.nav_buttons[name]
            button.configure(bg="#59326d" if selected else "#16101e",
                             fg="#ffffff" if selected else "#cfc0d7",
                             highlightbackground="#9466aa" if selected else "#16101e")
        self.views[page].pack(fill="both", expand=True)
        self.active_page = page

    def section(self, parent, title, subtitle=""):
        outer = tk.Frame(parent, bg="#0d0912")
        outer.pack(fill="x", padx=25, pady=(24, 13))
        tk.Label(outer, text="UNBOUND FREQUENCY  /  OPERATIONS",
                 bg="#0d0912", fg="#bd8dd4", font=("Segoe UI", 9, "bold"),
                 anchor="w").pack(fill="x")
        self.label(outer, title, 26, True).pack(fill="x", pady=(4, 4))
        if subtitle:
            self.label(outer, subtitle, 11, color="#baa9c6").pack(fill="x")

    def grid(self, parent, name, cols, widths=None):
        """Professional data card with striped rows and sortable headers."""
        card = tk.Frame(parent, bg="#211829", highlightthickness=1,
                        highlightbackground="#44344e")
        card.pack(fill="both", expand=True, padx=25, pady=(5, 10))
        titlebar = tk.Frame(card, bg="#211829", padx=14, pady=10)
        titlebar.pack(fill="x")
        self.label(titlebar, "CATALOGUE / " + name.upper(), 10, True,
                   "#d1a4e3").pack(side="left")
        self.label(titlebar, "Select an item to continue", 9,
                   color="#a998b5").pack(side="right")
        wrap = tk.Frame(card, bg="#15121b")
        wrap.pack(fill="both", expand=True)
        tree = ttk.Treeview(wrap, columns=cols, show="headings",
                            selectmode="browse", style="Studio.Treeview")
        for col in cols:
            tree.heading(col, text=col.replace("_", " ").title(),
                         command=lambda column=col, table=name:
                         self.sort_table(table, column))
            tree.column(col, width=(widths or {}).get(col, 145),
                        minwidth=95, stretch=True)
        vertical = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vertical.set,
                       xscrollcommand=horizontal.set)
        vertical.pack(side="right", fill="y")
        horizontal.pack(side="bottom", fill="x")
        tree.pack(side="left", fill="both", expand=True)
        tree.tag_configure("even", background="#1f1727")
        tree.tag_configure("odd", background="#17121f")
        self.tables[name] = tree
        if not hasattr(self, "_table_sort"):
            self._table_sort = {}
        return tree

    def actionbar(self, parent, actions):
        """Responsive action grid avoids clipping controls on laptop screens."""
        line = tk.Frame(parent, bg=parent.cget("bg"))
        line.pack(fill="x", padx=25, pady=(10, 17))
        columns = 2 if len(actions) >= 4 else max(1, len(actions))
        for col in range(columns):
            line.grid_columnconfigure(col, weight=1, uniform="actions")
        for index, (title, callback) in enumerate(actions):
            self.button(line, title, callback,
                        "primary" if index == 0 else "secondary").grid(
                row=index // columns, column=index % columns,
                sticky="ew", padx=(0, 9), pady=(0, 9))
        return line

    def sort_table(self, table, column):
        """Sort the visible catalogue without altering its database order."""
        widget = self.tables.get(table)
        if widget is None or column not in widget["columns"]:
            return
        ascending = not self._table_sort.get((table, column), False)
        self._table_sort[(table, column)] = ascending
        rows = [(widget.set(item, column), item)
                for item in widget.get_children("")]
        def value(row):
            raw = str(row[0]).strip().lower()
            try:
                return (0, float(raw))
            except ValueError:
                return (1, raw)
        for index, (_label, item) in enumerate(
                sorted(rows, key=value, reverse=not ascending)):
            widget.move(item, "", index)

    def set_rows(self, name, rows):
        table = self.tables.get(name)
        if table is None:
            return
        previous = table.selection()
        for item in table.get_children():
            table.delete(item)
        for index, row in enumerate(rows):
            table.insert("", "end", iid=row[0], values=row[1:],
                         tags=("even" if index % 2 == 0 else "odd",))
        if previous and table.exists(previous[0]):
            table.selection_set(previous[0])
            table.see(previous[0])

    def selected_record(self, tab, records):
        selected = self.tables[tab].selection()
        if not selected:
            messagebox.showinfo("Select a record", "Select a row first.")
            return None
        return next((x for x in records if x["id"] == selected[0]), None)

    def refresh_feature_data(self):
        """Fetch private applications and tasks with other private HQ records."""
        return (
            self.api.list("uf_artist_applications", "*", {"order": "created_at.desc"}),
            self.api.list("uf_management_tasks", "*", {"order": "created_at.desc"}),
        )

    def apply_feature_data(self, values):
        self.applications, self.tasks = values
        self.render_feature_views()

    def render_feature_views(self):
        artists_by_id = {x["id"]: x["name"] for x in self.artists}
        releases_by_id = {x["id"]: x["title"] for x in self.releases}
        self.set_rows("artists", [
            (a["id"], a["name"], a["genre"], a["status"]) for a in self.artists
        ])
        self.set_rows("releases", [
            (r["id"], r["title"], artists_by_id.get(r["artist_id"], "Unknown"),
             r["status"], r.get("planned_date") or "—") for r in self.releases
        ])
        self.set_rows("applications", [
            (a["id"], a["artist_name"], a.get("genre", ""),
             a.get("status", "received"), a.get("created_at", "")[:10])
            for a in self.applications
        ])
        self.set_rows("tasks", [
            (t["id"], t["title"], t["priority"], t["status"],
             t.get("due_date") or "—") for t in self.tasks
        ])
        self.render_tracks()
        stats = {
            "Artists": len(self.artists),
            "Releases": len(self.releases),
            "Private tracks": len(self.tracks),
            "Pending reviews": sum(t.get("approval") == "review" for t in self.tracks),
            "Applications": len(self.applications),
            "Open tasks": sum(t.get("status") != "done" for t in self.tasks),
        }
        for key, widget in getattr(self, "metric_labels", {}).items():
            match = {"ARTISTS": "Artists", "RELEASES": "Releases",
                     "PRIVATE TRACKS": "Private tracks",
                     "PENDING REVIEWS": "Pending reviews"}[key]
            widget.configure(text=str(stats[match]))
        if hasattr(self, "dashboard_text"):
            self.dashboard_text.set("   |   ".join(
                f"{name}: {value}" for name, value in stats.items()
            ))
        if hasattr(self, "release_prep_box"):
            self.release_prep_box["values"] = [
                r["title"] + "  ·  " + artists_by_id.get(r["artist_id"], "")
                for r in self.releases
            ]
        if hasattr(self, "artist_box") and self.artists:
            self.artist_box["values"] = [a["name"] for a in self.artists]
        if hasattr(self, "status"):
            self.status.set(
                f"Connected · {len(self.artists)} artists · "
                f"{len(self.releases)} releases · {len(self.tracks)} private masters"
            )

    def build_dashboard(self, parent):
        self.section(parent, "LABEL CONTROL ROOM",
                     "Your artist roster, albums, private catalogue and next actions at a glance.")
        cards = tk.Frame(parent, bg="#0d0912")
        cards.pack(fill="x", padx=25, pady=(5, 15))
        stats = [
            ("ARTISTS", "0", "#c9a2e8"),
            ("RELEASES", "0", "#b5c9ed"),
            ("PRIVATE TRACKS", "0", "#b5e0c4"),
            ("PENDING REVIEWS", "0", "#e6b8c9"),
        ]
        self.metric_labels = {}
        for index, (name, count, color) in enumerate(stats):
            card = tk.Frame(cards, bg="#211629", padx=19, pady=19,
                            highlightthickness=1, highlightbackground="#493356")
            card.grid(row=0, column=index, sticky="nsew", padx=(0, 11))
            cards.grid_columnconfigure(index, weight=1)
            tk.Label(card, text=name, bg="#211629", fg="#baa3c9",
                     anchor="w", font=("Segoe UI", 9, "bold")).pack(fill="x")
            value = tk.Label(card, text=count, bg="#211629", fg=color,
                             anchor="w", font=("Segoe UI", 30, "bold"))
            value.pack(fill="x", pady=(8, 0))
            self.metric_labels[name] = value
        self.dashboard_text = tk.StringVar(value="Loading private label status…")
        self.label(parent, "QUICK ACTIONS", 12, True, "#c99be0").pack(
            fill="x", padx=26, pady=(14, 4))
        actions = tk.Frame(parent, bg="#0d0912")
        actions.pack(fill="x", padx=25)
        options = [
            ("↑  IMPORT RECORDINGS", lambda: self.navigate("Upload Centre"), "primary"),
            ("♫  WAV VISUALISER", self.open_wav_visualizer, "secondary"),
            ("♫  REVIEW MASTERS", lambda: self.navigate("Track Vault"), "secondary"),
            ("▣  RELEASE PLANNER", lambda: self.navigate("Releases"), "secondary"),
        ]
        for name, callback, variant in options:
            self.button(actions, name, callback, variant).pack(
                side="left", padx=(0, 11), pady=8)
        workflow = tk.Frame(parent, bg="#1d1527", padx=23, pady=20)
        workflow.pack(fill="x", padx=25, pady=(20, 0))
        self.label(workflow, "YOUR NEXT RELEASE  /  FIVE-STEP WORKFLOW",
                   12, True, "#d7a9ed").pack(fill="x", pady=(0, 13))
        tk.Label(workflow,
                 text="01  Import masters     →     02  Review versions     →     "
                      "03  Approve     →     04  Prepare metadata     →     "
                      "05  Submit through DistroKid",
                 bg="#1d1527", fg="#f0e2f5",
                 font=("Segoe UI", 10, "bold"), anchor="w",
                 wraplength=900, justify="left").pack(fill="x")
        self.label(workflow,
                   "Uploading is never publishing. Your masters are kept in "
                   "private Supabase Storage until you choose to distribute them.",
                   10, color="#b4cebd").pack(fill="x", pady=(13, 0))
        self.actionbar(parent, [
            ("SYNC EVERYTHING", self.refresh),
            ("OPEN MANAGEMENT HALL", lambda: webbrowser.open(
                "https://jayccreationzz.github.io/unbound-frequency/management.html")),
            ("OPEN DISTROKID", lambda: webbrowser.open("https://distrokid.com/mymusic/")),
        ])

    def build_upload(self, parent):
        self.section(parent, "UPLOAD CENTRE",
                     "01  Select artist   →   02  Select recordings   →   03  Save private drafts")
        shell = tk.Frame(parent, bg="#1c1425", padx=22, pady=20)
        shell.pack(fill="x", padx=25, pady=(0, 8))
        self.label(shell, "DESTINATION  /  PRIVATE MASTER VAULT",
                   12, True, "#d8a5ed").pack(anchor="w", pady=(0, 10))
        self.label(shell, "Artist", 11, True).pack(anchor="w")
        self.artist_var = tk.StringVar()
        self.artist_box = ttk.Combobox(
            shell, textvariable=self.artist_var, state="readonly", width=42)
        self.artist_box.pack(fill="x", pady=(4, 14))
        self.artist_box.bind("<<ComboboxSelected>>",
                             lambda _e: self.update_releases())
        self.label(shell, "Album / EP  ·  optional", 11, True).pack(anchor="w")
        self.release_var = tk.StringVar()
        self.release_box = ttk.Combobox(
            shell, textvariable=self.release_var, state="readonly", width=42)
        self.release_box.pack(fill="x", pady=(4, 14))
        self.label(shell, "Custom title  ·  single upload only", 11, True).pack(anchor="w")
        self.track_title = tk.Entry(shell, font=("Segoe UI", 11),
                                    bg="#110e17", fg="#fff", insertbackground="#fff",
                                    relief="flat", highlightthickness=1,
                                    highlightbackground="#654779")
        self.track_title.pack(fill="x", ipady=10, pady=(4, 16))
        self.batch_files = []
        self.file_path = ""
        self.file_text = self.label(
            shell, "NO AUDIO IN QUEUE", 10, True, "#c6b6cf")
        self.file_text.pack(anchor="w", pady=(0, 6))
        self.file_list = tk.Listbox(
            shell, height=5, selectmode="browse", bg="#100d16",
            fg="#e7d7ee", bd=0, highlightthickness=1,
            highlightbackground="#5b4269", selectbackground="#653a7a",
            font=("Segoe UI", 10))
        self.file_list.pack(fill="x", pady=(0, 13))
        actions = tk.Frame(shell, bg=shell.cget("bg"))
        actions.pack(fill="x")
        self.button(actions, "＋  ADD AUDIO FILES", self.choose_files,
                    "secondary").pack(side="left", padx=(0, 10))
        self.button(actions, "REMOVE SELECTED", self.remove_selected_file,
                    "ghost").pack(side="left", padx=(0, 8))
        self.button(actions, "CLEAR QUEUE", self.clear_upload_queue,
                    "ghost").pack(side="left")
        self.button(actions, "VISUALISE WAV", self.visualize_queued_wav,
                    "secondary").pack(side="left", padx=(10, 0))
        self.upload_button = self.button(
            actions, "UPLOAD PRIVATE DRAFTS →", self.start_batch_upload)
        self.upload_button.pack(side="right")
        self.upload_button.configure(state="disabled")
        self.upload_progress = ttk.Progressbar(
            parent, orient="horizontal", mode="determinate", maximum=100,
            style="Studio.Horizontal.TProgressbar")
        self.upload_progress.pack(fill="x", padx=25, pady=(19, 10))
        self.upload_hint = self.label(
            parent, "Choose an artist and one or more recordings to begin.",
            10, color="#beaace")
        self.upload_hint.pack(fill="x", padx=25)
        self.label(parent,
                   "🔒  All recordings stay private. Uploading never distributes "
                   "music to DistroKid or publishes it on the website.",
                   10, color="#a9c5b5").pack(fill="x", padx=25, pady=(17, 0))

    def remove_selected_file(self):
        indexes = self.file_list.curselection()
        if not indexes:
            return
        self.batch_files.pop(indexes[0])
        self.file_list.delete(indexes[0])
        self.file_text.configure(text=f"{len(self.batch_files)} FILE(S) QUEUED")
        self.upload_button.configure(
            state="normal" if self.batch_files else "disabled")
        if not self.batch_files:
            self.file_path = ""
            self.upload_hint.configure(text="Choose audio recordings to begin.")

    def clear_upload_queue(self):
        self.batch_files = []
        self.file_path = ""
        self.file_list.delete(0, "end")
        self.file_text.configure(text="NO AUDIO IN QUEUE")
        self.upload_hint.configure(
            text="Choose an artist and one or more recordings to begin.")
        self.upload_button.configure(state="disabled")
        self.upload_progress["value"] = 0

    def choose_files(self):
        paths = filedialog.askopenfilenames(
            title="Add audio masters to your private upload queue",
            filetypes=[
                ("Music masters", "*.wav *.flac *.mp3 *.aiff *.aif *.m4a"),
                ("All files", "*.*"),
            ],
        )
        if not paths:
            return
        accepted = [
            p for p in paths if pathlib.Path(p).suffix.lower() in self.FORMATS
        ]
        self.batch_files = list(dict.fromkeys(self.batch_files + accepted))
        self.file_list.delete(0, "end")
        total = 0
        for path in self.batch_files:
            file = pathlib.Path(path)
            total += file.stat().st_size if file.exists() else 0
            self.file_list.insert("end", file.name)
        if self.batch_files:
            self.file_path = self.batch_files[0]
        self.file_text.configure(
            text=f"{len(self.batch_files)} FILE(S) QUEUED   /   "
                 f"{total / 1048576:.1f} MB TOTAL")
        self.upload_hint.configure(
            text="Review the artist, release and filenames before saving private drafts.")
        self.upload_button.configure(
            state="normal" if self.batch_files else "disabled")
        if len(self.batch_files) == 1 and not self.track_title.get():
            self.track_title.insert(0, pathlib.Path(self.batch_files[0]).stem)

    def start_batch_upload(self):
        if self.busy:
            self.status.set("Another HQ operation is running. Finish it first.")
            return
        if self.api.role not in ("owner", "editor"):
            messagebox.showerror("Permission denied",
                                 "Only Owner and Editor can upload private masters.")
            return
        if not self.batch_files:
            messagebox.showinfo("Upload queue", "Add audio masters first.")
            return
        artist = next(
            (a for a in self.artists if a["name"] == self.artist_var.get()),
            None)
        if not artist:
            messagebox.showwarning("Select artist", "Choose the intended artist.")
            return
        release = next(
            (r for r in self.releases
             if r["artist_id"] == artist["id"]
             and r["title"] == self.release_var.get()),
            None)
        tasks = list(self.batch_files)
        override = self.track_title.get().strip()
        if len(tasks) == 1 and override and len(override) > 250:
            messagebox.showwarning("Title", "Maximum 250 characters.")
            return
        for path in tasks:
            f = pathlib.Path(path)
            if not f.is_file() or f.stat().st_size == 0:
                messagebox.showerror("Invalid audio",
                                     f"Missing or empty recording: {f.name}")
                return
            if f.suffix.lower() not in self.FORMATS:
                messagebox.showerror("Unsupported audio", f.name)
                return
        destination = release["title"] if release else "Unassigned"
        summary = (
            f"Artist: {artist['name']}\n"
            f"Release: {destination}\n"
            f"Recordings: {len(tasks)}\n\n"
            "Save these recordings as PRIVATE drafts?\n"
            "Nothing will be submitted to DistroKid."
        )
        if not messagebox.askyesno("Confirm private upload", summary):
            return
        self.upload_progress["value"] = 0
        self.upload_button.configure(state="disabled")
        self.upload_hint.configure(text="Uploading securely to Supabase…")
        def work():
            completed = []
            for i, path in enumerate(tasks, start=1):
                display_name = pathlib.Path(path).name
                self.after(0, lambda number=i, filename=display_name:
                           self.upload_hint.configure(
                               text=f"Uploading {number} of {len(tasks)}: {filename}"))
                ext = pathlib.Path(path).suffix.lower()
                title = (override if len(tasks) == 1 and override
                         else pathlib.Path(path).stem)
                self.api.upload_master(
                    path, artist["id"], release["id"] if release else None,
                    title, self.FORMATS[ext])
                completed.append(title)
                percent = i / len(tasks) * 100
                self.after(0, lambda n=percent:
                           self.upload_progress.configure(value=n))
            return completed
        def done(titles):
            self.clear_upload_queue()
            self.upload_progress["value"] = 100
            self.track_title.delete(0, "end")
            self.status.set(
                f"SUCCESS  /  {len(titles)} private draft(s) uploaded — not published")
            self.upload_hint.configure(
                text="Upload complete. Open Track Vault to review your recordings.")
            self.refresh()
            self.navigate("Track Vault")
        if not self.run_job(work, done):
            self.upload_button.configure(state="normal")

    def build_track_vault(self, parent):
        self.section(parent, "PRIVATE TRACK VAULT",
                     "Search masters, review mixes, approve recordings and listen privately.")
        wrap = tk.Frame(parent, bg="#0d0912")
        wrap.pack(fill="x", padx=16)
        self.vault_query = tk.StringVar()
        self.vault_query.trace_add("write", lambda *_: self.render_tracks())
        tk.Entry(wrap, textvariable=self.vault_query, font=("Segoe UI", 11)).pack(
            side="left", fill="x", expand=True, padx=(0, 9), ipady=6)
        self.vault_status = ttk.Combobox(wrap, values=("All",) + APPROVAL,
                                         state="readonly", width=15)
        self.vault_status.set("All")
        self.vault_status.pack(side="left")
        self.vault_status.bind("<<ComboboxSelected>>", lambda _: self.render_tracks())
        tree = self.grid(parent, "vault",
                         ("artist", "title", "release", "approval", "format", "size_mb"),
                         {"title": 270, "artist": 170, "release": 170})
        tree.bind("<Double-Button-1>", lambda _e: self.preview_selected())
        self.vault_count = self.label(parent, "No tracks loaded", 10,
                                      color="#bdabcb")
        self.vault_count.pack(fill="x", padx=20)
        self.actionbar(parent, [
            ("WAV VISUALISER", self.visualize_private_wav),
            ("♫  PRIVATE PREVIEW", self.preview_selected),
            ("✓  REVIEW / APPROVE", self.approve_selected),
            ("→  RELEASE PREP", lambda: self.navigate("Release Prep")),
            ("↻  REFRESH", self.refresh),
        ])

    def render_tracks(self):
        if not hasattr(self, "vault_query"):
            return
        query = self.vault_query.get().lower()
        status = self.vault_status.get()
        artists = {a["id"]: a["name"] for a in self.artists}
        releases = {r["id"]: r["title"] for r in self.releases}
        rows = []
        for t in self.tracks:
            artist = artists.get(t["artist_id"], "Unknown")
            title = t["title"]
            if query not in (artist + " " + title).lower():
                continue
            if status != "All" and status != t["approval"]:
                continue
            rows.append((t["id"], artist, title, releases.get(t.get("release_id"), "Unassigned"),
                         t["approval"], t["mime_type"].split("/")[-1],
                         round(t["file_size"] / 1048576, 1)))
        self.set_rows("vault", rows)
        if hasattr(self, "vault_count"):
            self.vault_count.configure(
                text=f"{len(rows)} of {len(self.tracks)} masters · "
                     "Double-click a row to listen privately.")

    def open_wav_visualizer(self):
        """Open any local WAV for in-app playback, no account upload required."""
        path = filedialog.askopenfilename(
            title="Open a local WAV recording",
            filetypes=[("WAV recordings", "*.wav"), ("All files", "*.*")])
        if path:
            self._open_wav_window(path)

    def _open_wav_window(self, path, cleanup=None):
        try:
            if not pathlib.Path(path).is_file() or pathlib.Path(path).suffix.lower() != ".wav":
                raise ValueError("Choose a valid local .wav file.")
            previous = getattr(self, "_wav_viewer", None)
            if previous is not None and previous.winfo_exists():
                previous.close()
            viewer = VisualizerWindow(self, path, cleanup=cleanup)
            self._wav_viewer = viewer
            viewer.lift()
            return viewer
        except Exception as error:
            if cleanup:
                cleanup()
            messagebox.showerror("WAV Visualiser", str(error), parent=self)
            return None

    def visualize_queued_wav(self):
        """Preview the selected queued file locally before it reaches private storage."""
        selection = self.file_list.curselection()
        if not self.batch_files:
            return self.open_wav_visualizer()
        path = self.batch_files[selection[0]] if selection else self.batch_files[0]
        if pathlib.Path(path).suffix.lower() != ".wav":
            return messagebox.showinfo("WAV Visualiser",
                "Select a .wav file in the queue. Other audio formats are not "
                "yet supported by the reactive visualiser.")
        self._open_wav_window(path)

    def visualize_private_wav(self):
        """Download a selected authorised WAV using a 120-second signed URL.

        No permanent cache: private master exists only in a system temporary
        directory, removed after the viewer is closed.
        """
        track = self.selected_record("vault", self.tracks)
        if track is None:
            return
        if not str(track.get("original_filename") or track.get("storage_path", "")).lower().endswith(".wav"):
            return messagebox.showinfo(
                "WAV Visualiser", "The selected private master is not a WAV recording.")
        if self.busy:
            return messagebox.showinfo(
                "HQ is busy", "Finish the active HQ operation first.")
        self.status.set("Preparing secure temporary private WAV playback…")
        def load_private():
            folder = tempfile.TemporaryDirectory(prefix="uf_hq_listen_")
            try:
                signed = self.api.sign_audio(track["storage_path"])
                link = (signed if signed.startswith("https://") else
                        self.api.BASE + "/storage/v1" + signed)
                destination = pathlib.Path(folder.name) / "private-preview.wav"
                total = 0
                with requests.get(link, stream=True, timeout=(15, 65)) as response:
                    response.raise_for_status()
                    if int(response.headers.get("content-length") or 0) > MAX_PRIVATE_DOWNLOAD:
                        raise ValueError("WAV exceeds the private preview size limit (512 MB).")
                    with destination.open("wb") as output:
                        for part in response.iter_content(chunk_size=1024 * 1024):
                            if part:
                                total += len(part)
                                if total > MAX_PRIVATE_DOWNLOAD:
                                    raise ValueError("WAV exceeds the private preview size limit (512 MB).")
                                output.write(part)
                if total == 0:
                    raise ValueError("Private WAV preview was empty.")
                return str(destination), folder
            except Exception:
                folder.cleanup()
                raise
        def loaded(result):
            local_path, folder = result
            self._open_wav_window(local_path, cleanup=folder.cleanup)
            self.status.set("WAV is playing locally; temporary audio is deleted on close.")
        self.run_job(load_private, loaded)

    def preview_selected(self):
        t = self.selected_record("vault", self.tracks)
        if t is not None:
            self.status.set("Creating a short-lived private preview link…")
            def done(url):
                complete = url if url.startswith("http") else self.api.BASE + "/storage/v1" + url
                webbrowser.open(complete)
                self.status.set("Private link opened. Never share this temporary link.")
            self.run_job(lambda: self.api.sign_audio(t["storage_path"]), done)

    def approve_selected(self):
        t = self.selected_record("vault", self.tracks)
        if t is None:
            return
        if self.api.role not in ("owner", "editor"):
            return messagebox.showerror("Not authorised", "Only owner/editor can review masters.")
        self.editor_dialog(
            "Track review — " + t["title"],
            [{"key": "approval", "label": "Approval", "options": APPROVAL}],
            t,
            lambda values: self.api.update("uf_master_tracks", t["id"], values),
        )

    def build_artists(self, parent):
        self.section(parent, "ARTIST MANAGEMENT",
                     "Add artists to the private roster. Keep approved identities and lore intact.")
        self.grid(parent, "artists", ("name", "genre", "stage"),
                  {"name": 230, "genre": 270})
        self.actionbar(parent, [
            ("ADD ARTIST", self.add_artist),
            ("ADD ALBUM FOR SELECTED", self.add_album_for_selected_artist),
            ("EDIT SELECTED", self.edit_artist),
            ("VIEW PUBLIC ARTIST", self.open_artist),
            ("REFRESH", self.refresh),
        ])

    def artist_fields(self):
        return [
            {"key": "name", "label": "Artist name", "required": True},
            {"key": "slug", "label": "Slug  ·  leave blank to generate from the name"},
            {"key": "genre", "label": "Genre"},
            {"key": "status", "label": "Status", "options": ARTIST_STATUSES},
            {"key": "public_profile_url", "label": "Public profile URL"},
            {"key": "owner_notes", "label": "Private notes", "multiline": True},
        ]

    def add_artist(self, continue_to_album=False):
        if self.api.role not in ("owner", "editor"):
            return messagebox.showerror("Not authorised", "This role cannot add artists.")
        created = {}

        def save(data):
            payload = artist_insert_payload(data, self.artists)
            created["name"] = payload["name"]
            return self.api.insert("uf_managed_artists", payload)

        def after_save():
            if continue_to_album and created.get("name"):
                self.add_album(created["name"])

        self.editor_dialog(
            "Add artist", self.artist_fields(), {"status": "development"}, save,
            after_save=after_save if continue_to_album else None)

    def add_album_for_selected_artist(self):
        artist = self.selected_record("artists", self.artists)
        if artist:
            self.add_album(artist["name"])

    def edit_artist(self):
        artist = self.selected_record("artists", self.artists)
        if not artist:
            return
        if self.api.role not in ("owner", "editor"):
            return messagebox.showerror("Not authorised", "This role cannot edit artists.")
        self.editor_dialog(
            "Artist — " + artist["name"],
            [{"key": "genre", "label": "Genre"},
             {"key": "status", "label": "Status",
              "options": ("official", "development", "archived")},
             {"key": "owner_notes", "label": "Private notes", "multiline": True}],
            artist,
            lambda data: self.api.update("uf_managed_artists", artist["id"], data),
        )

    def open_artist(self):
        artist = self.selected_record("artists", self.artists)
        if artist:
            url = artist.get("public_profile_url")
            if url and url.startswith("https://"):
                webbrowser.open(url)
            else:
                webbrowser.open(
                    "https://jayccreationzz.github.io/unbound-frequency/artists.html")

    def build_releases(self, parent):
        self.section(parent, "RELEASE PLANNER",
                     "Add albums and other releases, then manage production stages and dates. Internal changes don't auto-publish.")
        self.grid(parent, "releases", ("title", "artist", "stage", "date"),
                  {"title": 280, "artist": 210})
        self.actionbar(parent, [
            ("ADD ALBUM", self.add_album),
            ("ADD ARTIST", self.add_artist),
            ("EDIT RELEASE", self.edit_release),
            ("OPEN DISTROKID", lambda: webbrowser.open("https://distrokid.com/mymusic/")),
        ])

    def release_fields(self):
        return [
            {"key": "title", "label": "Album / release title", "required": True},
            {"key": "release_kind", "label": "Release type", "options": KINDS},
            {"key": "status", "label": "Production stage", "options": STATUS},
            {"key": "planned_date", "label": "Planned YYYY-MM-DD", "date": True},
            {"key": "distributor", "label": "Distributor"},
            {"key": "distribution_url", "label": "Streaming URL"},
            {"key": "private_notes", "label": "Private notes", "multiline": True},
        ]

    def add_release(self):
        """Keep the previous action name available for existing HQ shortcuts."""
        return self.add_album()

    def add_album(self, artist_name=None):
        if self.api.role not in ("owner", "editor"):
            return messagebox.showerror("Not authorised", "This role cannot add albums.")
        if not self.artists:
            if messagebox.askyesno(
                    "Add an artist first",
                    "Albums belong to an artist on the private roster.\n\n"
                    "Add an artist now?"):
                self.add_artist(continue_to_album=True)
            return
        artist_names = [a["name"] for a in self.artists] + [NEW_ARTIST_OPTION]
        fields = [{"key": "artist", "label": "Artist  ·  choose a roster name or add a new artist",
                   "options": artist_names, "required": True}] + self.release_fields()
        defaults = {"release_kind": "album", "status": "planning"}
        if artist_name and artist_name in artist_names:
            defaults["artist"] = artist_name

        def intercept(data, win):
            if data.get("artist") != NEW_ARTIST_OPTION:
                return False
            win.grab_release()
            win.destroy()
            self.add_artist(continue_to_album=True)
            return True

        def save(data):
            return self.api.insert(
                "uf_managed_releases",
                release_insert_payload(data, self.artists, self.releases))

        self.editor_dialog("Add album", fields, defaults, save, intercept=intercept)

    def edit_release(self):
        r = self.selected_record("releases", self.releases)
        if not r:
            return
        if self.api.role not in ("owner", "editor"):
            return messagebox.showerror("Not authorised", "This role cannot edit releases.")
        self.editor_dialog("Release — " + r["title"], self.release_fields(), r,
                           lambda data: self.api.update("uf_managed_releases", r["id"], data))

    def build_applications(self, parent):
        self.section(parent, "ARTIST SUBMISSIONS",
                     "Private review queue. Formspree intake remains a separate authenticated service.")
        self.grid(parent, "applications", ("artist", "genre", "stage", "received"),
                  {"artist": 280})
        self.actionbar(parent, [
            ("REVIEW SELECTED", self.review_application),
            ("OPEN FORMSPREE", lambda: webbrowser.open("https://formspree.io/")),
        ])

    def review_application(self):
        r = self.selected_record("applications", self.applications)
        if not r:
            return
        fields = [
            {"key": "status", "label": "Review stage", "options": REVIEW},
            {"key": "internal_notes", "label": "Private notes", "multiline": True},
        ]
        self.editor_dialog("Applicant — " + r["artist_name"], fields, r,
                           lambda data: self.api.update("uf_artist_applications", r["id"], data))

    def build_tasks(self, parent):
        self.section(parent, "OPERATIONS BOARD",
                     "Tasks sync with the website Management Hall.")
        self.grid(parent, "tasks", ("title", "priority", "stage", "due"),
                  {"title": 340})
        self.actionbar(parent, [
            ("ADD TASK", self.add_task),
            ("UPDATE TASK", self.edit_task),
        ])

    def task_fields(self):
        return [
            {"key": "title", "label": "Task title", "required": True},
            {"key": "description", "label": "Details", "multiline": True},
            {"key": "priority", "label": "Priority", "options": PRIORITY},
            {"key": "status", "label": "Stage", "options": TASK_STATUS},
            {"key": "due_date", "label": "Due YYYY-MM-DD", "date": True},
        ]

    def add_task(self):
        self.editor_dialog("Create task", self.task_fields(),
                           {"priority": "normal", "status": "todo"},
                           lambda data: self.api.insert("uf_management_tasks", data))

    def edit_task(self):
        item = self.selected_record("tasks", self.tasks)
        if item:
            self.editor_dialog("Task — " + item["title"], self.task_fields(), item,
                               lambda data: self.api.update("uf_management_tasks", item["id"], data))

    def build_release_prep(self, parent):
        self.section(parent, "DISTROKID RELEASE PREPARATION",
                     "Generate a metadata checklist locally; no automatic DistroKid submission.")
        self.label(parent, "Select album or EP", 12).pack(anchor="w", padx=18)
        self.release_prep_box = ttk.Combobox(parent, state="readonly")
        self.release_prep_box.pack(fill="x", padx=18, pady=(4, 10))
        self.actionbar(parent, [
            ("EXPORT RELEASE MANIFEST", self.export_manifest),
            ("OPEN DISTROKID MY MUSIC", lambda: webbrowser.open("https://distrokid.com/mymusic/")),
        ])
        self.label(parent, "Only approved private recordings should be used for release. "
                   "Review correct final artwork, metadata, songwriter credits, "
                   "samples, lyrics and distribution rights before uploading.", 11,
                   color="#c1aaca").pack(fill="x", padx=18, pady=16)

    def export_manifest(self):
        index = self.release_prep_box.current()
        if index < 0 or index >= len(self.releases):
            return messagebox.showinfo("Select release", "Choose a release first.")
        release = self.releases[index]
        artist = next((a for a in self.artists if a["id"] == release["artist_id"]), None)
        if not artist:
            return
        tracks = [x for x in self.tracks if x.get("release_id") == release["id"]]
        incomplete = [t for t in tracks if t.get("approval") != "approved"]
        if incomplete or not tracks:
            detail = (
                f"{len(incomplete)} track(s) are not approved."
                if tracks else "There are no private tracks assigned to this release."
            )
            if not messagebox.askyesno(
                "Release preparation check",
                detail + "\n\nExport a draft checklist anyway? "
                         "Nothing will be submitted to DistroKid.",
            ):
                return
        payload = release_manifest(artist, release, tracks)
        dest = filedialog.asksaveasfilename(
            title="Save local DistroKid preparation manifest",
            initialfile=artist["name"].replace(" ", "-") + "-release-prep.json",
            defaultextension=".json", filetypes=[("JSON", "*.json")])
        if dest:
            pathlib.Path(dest).write_text(json.dumps(payload, indent=2), encoding="utf-8")
            messagebox.showinfo("Release prep", "Export saved locally. Not submitted to DistroKid.")

    def build_artwork_qa(self, parent):
        self.section(parent, "ALBUM ARTWORK QUALITY CONTROL",
                     "Inspect artwork locally without replacing approved label images.")
        self.art_status = tk.StringVar(value="Choose an official cover JPG or PNG for inspection.")
        self.button(parent, "CHECK ALBUM ARTWORK", self.check_artwork).pack(
            anchor="w", padx=18, pady=10)
        tk.Label(parent, textvariable=self.art_status, bg="#211629", fg="#e9d8f0",
                 justify="left", wraplength=800, font=("Segoe UI", 12),
                 padx=20, pady=20).pack(fill="x", padx=18, pady=12)

    def check_artwork(self):
        path = filedialog.askopenfilename(
            title="Choose album artwork to validate",
            filetypes=[("Album artwork", "*.png *.jpg *.jpeg")])
        if not path:
            return
        try:
            info = validate_artwork(path)
            self.art_status.set(
                f"{pathlib.Path(path).name}\n"
                f"{info['width']} × {info['height']} · {info['format']} · {info['mode']}\n"
                f"{info['message']}\n"
                "This is a local check only. Artwork remains unchanged.")
        except Exception as e:
            messagebox.showerror("Artwork check failed", str(e))

    def editor_dialog(self, title, fields, record, writer, intercept=None, after_save=None):
        """Generic safe metadata editor; server-side RLS authorises actual writes."""
        if self.api.role not in ("owner", "editor", "reviewer"):
            return messagebox.showerror("Access", "Staff login required.")
        if self.api.role == "reviewer" and title.startswith(
                ("Artist", "Release", "Add release", "Add artist", "Add album")):
            return messagebox.showerror("Access", "Reviewers cannot edit artist or release data.")
        win = tk.Toplevel(self)
        win.title(title + " · Unbound Frequency HQ")
        win.configure(bg="#17111f")
        width = min(650, self.winfo_screenwidth() - 90)
        height = min(max(440, 165 + 75 * len(fields)),
                     self.winfo_screenheight() - 110)
        win.geometry(str(width) + "x" + str(height))
        win.minsize(430, 380)
        win.transient(self)
        win.grab_set()
        controls = {}
        header = tk.Frame(win, bg="#201629", padx=25, pady=17)
        header.pack(fill="x")
        heading = ("CREATE PRIVATE LABEL RECORD"
                   if title.lower().startswith("add")
                   else "EDIT PRIVATE LABEL RECORD")
        self.label(header, heading, 10, True, "#c49bda").pack(fill="x")
        self.label(header, title, 22, True).pack(fill="x", pady=(4, 0))
        area = tk.Frame(win, bg="#17111f")
        area.pack(fill="both", expand=True)
        canvas = tk.Canvas(area, bg="#17111f", highlightthickness=0)
        scroll = ttk.Scrollbar(area, orient="vertical",
                               command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        body = tk.Frame(canvas, bg="#17111f", padx=25, pady=15)
        inside = canvas.create_window((0, 0), window=body, anchor="nw")
        body.bind("<Configure>", lambda _e: canvas.configure(
            scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(
            inside, width=event.width))
        win.bind("<MouseWheel>", lambda event: canvas.yview_scroll(
            -1 if event.delta > 0 else 1, "units"))
        for f in fields:
            key = f["key"]
            self.label(body, f["label"], 10).pack(fill="x", pady=(6, 2))
            value = record.get(key, "") or ""
            if f.get("options"):
                control = ttk.Combobox(body, values=f["options"], state="readonly")
                control.set(value or str(f["options"][0]))
            elif f.get("multiline"):
                control = tk.Text(body, height=3, wrap="word")
                control.insert("1.0", value)
            else:
                control = tk.Entry(body)
                control.insert(0, str(value))
            control.pack(fill="x", pady=(0, 4))
            controls[key] = control

        def save():
            data = {}
            for f in fields:
                w = controls[f["key"]]
                v = w.get("1.0", "end").strip() if isinstance(w, tk.Text) else w.get().strip()
                data[f["key"]] = v
            if intercept and intercept(data, win):
                return
            data = {}
            for f in fields:
                w = controls[f["key"]]
                v = w.get("1.0", "end").strip() if isinstance(w, tk.Text) else w.get().strip()
                if f.get("required") and not v:
                    return messagebox.showwarning("Required", f["label"] + " is required.", parent=win)
                if f.get("date") and v:
                    try:
                        datetime.date.fromisoformat(v)
                    except ValueError:
                        return messagebox.showwarning("Date", "Use YYYY-MM-DD.", parent=win)
                if f.get("date") and not v:
                    v = None
                if f["key"].endswith("_url") and v and not v.startswith("https://"):
                    return messagebox.showwarning("URL", "Use an HTTPS URL.", parent=win)
                data[f["key"]] = v
            if self.busy:
                messagebox.showwarning(
                    "Operation in progress",
                    "Finish the current HQ task before saving another record.",
                    parent=win)
                return
            self.status.set("SAVING  /  Sending changes to the private workspace…")
            def completed(_result):
                if win.winfo_exists():
                    win.grab_release()
                    win.destroy()
                self.refresh(after_save)
            self.run_job(lambda: writer(data), completed)

        self.polish_forms(body)
        buttons = tk.Frame(win, bg="#201629", padx=23, pady=16)
        buttons.pack(fill="x")
        self.button(buttons, "SAVE CHANGES", save).pack(
            side="left", fill="x", expand=True, padx=(0, 10))
        self.button(buttons, "CANCEL", win.destroy,
                    "secondary").pack(side="left")
        win.bind("<Escape>", lambda _e: win.destroy())
