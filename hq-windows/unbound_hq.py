"""Unbound Frequency HQ 2.0 — Native Windows studio.

Windows 10/11, shared Supabase private Management Hall backend.
Never bundle service keys or store the owner's password locally.
Uploading audio NEVER sends it to DistroKid or publishes to GitHub Pages.
"""
import os
import pathlib
import threading
import uuid
import webbrowser
import tkinter as tk
from tkinter import messagebox, ttk

import requests
from tusclient import client as tus_client
from hq_features import HQFeatures
from branding import brand_icon
from updater import BUILD_SHA, VERSION, latest_available_installer, compare_installers
from PIL import Image, ImageTk

import aero
from aero_shell import AeroShell
from cover_art import (
    COVER_BUCKET, MIGRATION_HINT, CoverLibrary, inspect_cover, remote_cover_path,
    store_cached_bytes,
)
from hq_settings import load_settings, save_settings
from media_keys import MediaKeyListener, shortcut_action, typing_widget
from notify import windows_toast
from release_calendar import reminder_digest, upcoming_reminders

URL = "https://pljvovvcfeacrncdhzev.supabase.co"
PUB = "sb_publishable_zlc0xO4dOu2TKI9jl-WQpw_iwKbuN2n"
PROJECT = "pljvovvcfeacrncdhzev"
BUCKET = "uf-private-masters"
FORMATS = {
    ".wav": "audio/wav", ".flac": "audio/flac", ".mp3": "audio/mpeg",
    ".aiff": "audio/aiff", ".aif": "audio/aiff", ".m4a": "audio/mp4",
}
BG, PANEL, TEXT, DIM, ACCENT = (aero.BASE, aero.CARD, aero.TEXT, aero.DIM, aero.ACCENT)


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

    def insert(self, table, payload):
        return self.request("POST", "/rest/v1/" + table, json=payload)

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


class HQ(AeroShell, HQFeatures, tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"Unbound Frequency HQ {VERSION}")
        self.geometry("1040x700")
        self.minsize(980, 640)
        aero.init_fonts(self)
        self.configure(bg=BG)
        self._uf_icon = ImageTk.PhotoImage(brand_icon())
        self.iconphoto(True, self._uf_icon)
        self.api = API()
        self.FORMATS = FORMATS
        self.artists, self.releases, self.tracks = [], [], []
        self.applications, self.tasks = [], []
        self.file_path = ""
        self.busy = False
        self.covers = CoverLibrary()
        self.settings = load_settings()
        self._media_keys = MediaKeyListener()
        self._style()
        self._glass_window = tk.BooleanVar(master=self, value=False)
        aero.theme_window(self)
        self.protocol("WM_DELETE_WINDOW", self._quit)
        self.login_screen()

    def _quit(self):
        self._media_keys.stop()
        self.destroy()

    def _style(self):
        aero.apply_ttk(self)

    def label(self, parent, value, size=11, bold=False, color=TEXT):
        return tk.Label(parent, text=value, bg=parent.cget("bg"), fg=color,
                        font=aero.font(size, "semi" if bold else "normal"),
                        anchor="w")

    def button(self, parent, title, action, variant="primary"):
        """Glossy Aero button with hover and keyboard-focus feedback."""
        return aero.GlassButton(parent, title, action, variant)

    def polish_forms(self, widget):
        """Keep form fields consistent with the dark glass theme."""
        for child in widget.winfo_children():
            if isinstance(child, ttk.Entry):
                # ttk widgets use ttk.Style and do not accept classic Tk -bg/-fg.
                pass
            elif isinstance(child, tk.Entry):
                child.configure(
                    bg=aero.FIELD, fg=TEXT, insertbackground="#ffffff",
                    relief="flat", bd=0, highlightthickness=1,
                    highlightbackground=aero.LINE, highlightcolor=ACCENT,
                    selectbackground=aero.SELECT, selectforeground="#ffffff")
            elif isinstance(child, tk.Text):
                child.configure(bg=aero.FIELD, fg=TEXT,
                                insertbackground="#ffffff",
                                relief="flat", bd=0, padx=9, pady=8,
                                highlightthickness=1,
                                highlightbackground=aero.LINE, highlightcolor=ACCENT,
                                selectbackground=aero.SELECT)
            self.polish_forms(child)

    def clear(self):
        self.teardown_shell()
        for child in list(self.winfo_children()):
            child.destroy()

    def run_job(self, job, finished=None):
        if self.busy:
            if hasattr(self, "status"):
                self.status.set("BUSY  /  Finish the current operation first.")
            return False
        self.busy = True

        def work():
            try:
                result = job()
                self.after(0, lambda: self._complete(result, finished))
            except Exception as exc:
                msg = str(exc)
                self.after(0, lambda: self._fail(msg))

        threading.Thread(target=work, daemon=True).start()
        return True

    def _complete(self, result, finished):
        self.busy = False
        if finished:
            finished(result)

    def _fail(self, message):
        self.busy = False
        if hasattr(self, "status"):
            self.status.set("OPERATION FAILED  /  " + message)
        if hasattr(self, "upload_button") and hasattr(self, "batch_files"):
            try:
                if self.batch_files:
                    self.upload_button.configure(state="normal")
                    self.upload_hint.configure(
                        text="Upload interrupted. Review the error before retrying; "
                             "some files may already exist in the private vault.")
            except tk.TclError:
                pass
        messagebox.showerror("Unbound Frequency HQ", message)

    def login_screen(self):
        self.config(menu="")
        # Never let a signed-out user invoke stale workspace shortcuts.
        for number in range(1, 10):
            self.unbind_all(f"<Control-Key-{number}>")
        self.unbind_all("<Control-k>")
        self.unbind_all("<Control-K>")
        self.unbind_all("<F10>")
        for sequence in ("<space>", "<Left>", "<Right>", "<Up>", "<Down>"):
            self.unbind_all(sequence)
        self.clear()
        self.status = tk.StringVar(value="Secure sign-in  ·  Private label operations")
        stage = tk.Canvas(self, bg=BG, highlightthickness=0, bd=0)
        stage.pack(fill="both", expand=True)
        scene = aero.Scene(stage)
        card = aero.SURFACE
        panel = tk.Frame(stage, bg=card)
        self.label(panel, "Staff email", 10, True, DIM).pack(fill="x")
        self.email = tk.Entry(panel, font=aero.font(12))
        self.email.pack(fill="x", ipady=10, pady=(6, 14))
        self.label(panel, "Password", 10, True, DIM).pack(fill="x")
        self.password = tk.Entry(panel, show="•", font=aero.font(12))
        self.password.pack(fill="x", ipady=10, pady=(6, 20))
        self.password.bind("<Return>", lambda _e: self.sign_in())
        self.email.bind("<Return>", lambda _e: self.password.focus_set())
        aero.GlassButton(panel, "Sign in", self.sign_in, height=42, size=11).pack(fill="x")
        aero.GlassButton(panel, "Open web Management Hall",
                         lambda: webbrowser.open(
                             "https://jayccreationzz.github.io/unbound-frequency/management.html"),
                         "ghost", height=38).pack(fill="x", pady=(10, 0))
        note = self.label(panel, "Private Supabase authentication. Your unreleased recordings "
                          "stay protected by staff roles and storage permissions.", 9, color=aero.FAINT)
        note.configure(wraplength=360, justify="left")
        note.pack(fill="x", pady=(16, 0))
        self.polish_forms(panel)
        item = stage.create_window(0, 0, window=panel, anchor="nw", width=370)
        logo = brand_icon().resize((44, 44), Image.LANCZOS)
        covers = [aero.cover_for({"slug": s}) for s in
                  ("saint-monroe", "sons-of-ragnarok", "necrostatic", "the-gallows-saints")]
        state = {}

        def paint(_e=None):
            w, h = stage.winfo_width(), stage.winfo_height()
            if w < 200 or h < 200:
                return
            img = aero.backdrop(w, h)
            cw, ch = 880, 520
            x0, y0 = (w - cw) // 2, (h - ch) // 2 - 10
            aero.glass(img, (x0, y0, x0 + cw, y0 + ch), 24, opacity=140, gloss=40, edge=130)
            # Collage of roster artwork.
            for i, cover in enumerate(covers):
                cx, cy = x0 + 30 + (i % 2) * 196, y0 + 30 + (i // 2) * 196
                aero.shadow(img, (cx, cy, cx + 182, cy + 182), 16, 8, 150)
                aero.paste(img, aero.rounded(cover, 182, 16), cx, cy)
            right = (x0 + 440, y0 + 12, x0 + cw - 12, y0 + ch - 12)
            aero.glass(img, right, 16, flat=card, gloss=0, edge=50, drop=False)
            aero.paste(img, logo, right[0] + 28, right[1] + 30)
            scene.begin(img)
            scene.text(right[0] + 84, right[1] + 43, "Unbound Frequency", 15, "bold")
            scene.text(right[0] + 84, right[1] + 65, f"HQ Studio {VERSION}", 9, "semi", aero.ACCENT_SOFT)
            scene.text(right[0] + 28, right[1] + 118, "Sign in to your control room", 16, "bold")
            scene.text(x0 + 32, y0 + 448, "One label. No creative boundaries.", 14, "bold")
            scene.text(x0 + 32, y0 + 476, "Private label operations for Windows", 10, fill="#c8cfe3")
            state["status"] = scene.text(w / 2, y0 + ch + 26, self.status.get(), 10, fill="#dfe4f5", anchor="center")
            scene.commit()
            stage.coords(item, right[0] + 29, right[1] + 150)

        def update(*_a):
            if state.get("status") and stage.winfo_exists():
                stage.itemconfigure(state["status"], text=self.status.get())
        self.status.trace_add("write", update)
        stage.bind("<Configure>", paint)
        self.email.focus_set()

    def sign_in(self):
        email = self.email.get().strip()
        password = self.password.get()
        if not email or not password:
            messagebox.showwarning("Sign in", "Enter your staff email and password.")
            return
        self.status.set("Checking Supabase sign-in and staff role…")
        self.run_job(lambda: self.api.login(email, password),
                     lambda _: self.load_workspace())

    def load_workspace(self):
        """Professional desktop shell with permanent navigation and work area."""
        self.clear()
        self.status = tk.StringVar(value=f"Secure connection  ·  {self.api.role.capitalize()}")
        # Fit the control room to a Windows laptop as well as large monitors.
        width = min(1360, max(980, self.winfo_screenwidth() - 70))
        height = min(840, max(640, self.winfo_screenheight() - 90))
        self.geometry(f"{width}x{height}")
        self.build_shell()
        self.install_menu()
        self.bind_all("<Control-k>", self.open_quick_switch)
        self.bind_all("<Control-K>", self.open_quick_switch)
        self.bind_all("<F10>", self.popup_menu)
        self._bind_playback_shortcuts()
        self._media_keys.start(lambda action: self.after(0, lambda: self._handle_media_action(action)))
        self.refresh()

    def _bind_playback_shortcuts(self):
        for sequence in ("<space>", "<Left>", "<Right>", "<Up>", "<Down>"):
            self.bind_all(sequence, self._on_playback_shortcut)

    def _on_playback_shortcut(self, event):
        if typing_widget(event.widget):
            return
        action = shortcut_action(event.keysym)
        if action:
            self._handle_media_action(action)
            return "break"

    def _handle_media_action(self, action):
        if action == "play_pause":
            self._toggle()
        elif action == "next":
            self._skip(1)
        elif action == "previous":
            self._skip(-1)
        elif action == "stop":
            self._stop()
        elif action == "volume_up":
            self._nudge_volume(5)
        elif action == "volume_down":
            self._nudge_volume(-5)

    def _nudge_volume(self, delta):
        current = getattr(self, "_volume", 75)
        self._set_volume(max(0.0, min(1.0, (current + delta) / 100)))
        self._paint_progress()

    def popup_menu(self, _event=None):
        menu = getattr(self, "_app_menu", None)
        if menu is None or not self._live():
            return
        x = self.stage.winfo_rootx() + self.stage.winfo_width() - 200
        y = self.stage.winfo_rooty() + 62
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def toggle_glass_window(self):
        self._glass_window.set(aero.set_translucency(self, self._glass_window.get()))

    def open_quick_switch(self, _event=None):
        """Keyboard-accessible section switcher, never a second login surface."""
        if not getattr(self, "views", None):
            return
        if getattr(self, "_quick_switch", None) is not None:
            try:
                if self._quick_switch.winfo_exists():
                    self._quick_switch.lift()
                    return
            except tk.TclError:
                pass
        dialog = tk.Toplevel(self)
        self._quick_switch = dialog
        dialog.title("Go to section")
        dialog.configure(bg=aero.SURFACE)
        dialog.geometry("510x460")
        aero.theme_window(dialog)
        dialog.transient(self)
        dialog.grab_set()
        dialog.bind("<Escape>", lambda _e: dialog.destroy())
        wrapper = tk.Frame(dialog, bg=aero.SURFACE, padx=24, pady=22)
        wrapper.pack(fill="both", expand=True)
        self.label(wrapper, "Go to section", 16, True).pack(fill="x")
        self.label(wrapper, "Type a section name, then press Enter.", 10,
                   color=DIM).pack(fill="x", pady=(3, 14))
        query = tk.StringVar()
        search = tk.Entry(wrapper, textvariable=query, font=aero.font(12))
        self.polish_forms(wrapper)
        search.pack(fill="x", ipady=10)
        listing = tk.Listbox(wrapper, bg=aero.CARD, fg=TEXT,
                             selectbackground=aero.SELECT, selectforeground="#fff",
                             relief="flat", bd=0, highlightthickness=0,
                             font=aero.font(11), activestyle="none")
        listing.pack(fill="both", expand=True, pady=(12, 8))
        def populate(*_args):
            listing.delete(0, "end")
            for section, _build in self.tab_labels:
                if query.get().strip().lower() in section.lower():
                    listing.insert("end", section)
            if listing.size():
                listing.selection_set(0)
        def select(_event=None):
            selection = listing.curselection()
            if selection:
                self.navigate(listing.get(selection[0]))
                dialog.destroy()
        query.trace_add("write", populate)
        search.bind("<Return>", select)
        listing.bind("<Double-Button-1>", select)
        listing.bind("<Return>", select)
        search.bind("<Down>", lambda _e: listing.focus_set())
        populate()
        search.focus_set()

    def check_for_updates(self):
        """Check latest Windows Actions artifact; user explicitly controls installation."""
        if self.busy:
            self.status.set("Finish the current operation before checking updates.")
            return
        self.status.set("Checking GitHub for the latest verified Windows build…")
        def finished(build):
            state = compare_installers(BUILD_SHA, VERSION, build)
            if state == "unavailable":
                messagebox.showinfo(
                    "Unbound Frequency HQ updates",
                    "No downloadable successful Windows build was found. "
                    "Your current application remains unchanged.")
                self.status.set("No downloadable update found.")
                return
            current = (BUILD_SHA[:10] if BUILD_SHA else
                       "Source build (unknown commit)")
            latest = build["sha"][:10]
            digest = build.get("digest") or "Not advertised"
            version = build.get("version") or "Actions snapshot"
            asset_type = "EXE" if build.get("is_release") else "ZIP"
            if state == "current":
                messagebox.showinfo(
                    "Unbound Frequency HQ updates",
                    f"You're on the latest successful build.\n\n"
                    f"Version: {VERSION}\nBuild: {current}")
                self.status.set("Windows HQ is up to date.")
                return
            if state == "unknown":
                question = ("Your local source build has no embedded GitHub commit ID, "
                            "so it cannot be compared automatically.")
            else:
                question = "A newer successful Windows HQ build is available."
            message = (
                f"{question}\n\n"
                f"Installed: {VERSION} ({current})\n"
                f"Latest: {version} ({latest})\n"
                f"File: {build.get('artifact_name')}\n"
                f"SHA-256 of {asset_type}: {digest}\n\n"
                "Open GitHub to download? Close HQ before replacing its .exe. "
                "No automatic installation occurs."
            )
            if messagebox.askyesno("Unbound Frequency HQ updates", message):
                webbrowser.open(build["url"])
            self.status.set("Update check completed. No files were changed.")
        self.run_job(latest_available_installer, finished)

    def install_menu(self):
        """Native desktop menu for users who prefer conventional Windows controls."""
        import webbrowser
        menu = tk.Menu(self, tearoff=0)
        file_menu = tk.Menu(menu, tearoff=0)
        file_menu.add_command(label="Refresh catalogue", command=self.refresh)
        file_menu.add_separator()
        file_menu.add_command(label="Sign out", command=self.sign_out)
        menu.add_cascade(label="File", menu=file_menu)

        view_menu = tk.Menu(menu, tearoff=0)
        for index, (name, _build) in enumerate(self.tab_labels, start=1):
            view_menu.add_command(
                label=name, accelerator=f"Ctrl+{index}",
                command=lambda page=name: self.navigate(page))
        view_menu.add_separator()
        view_menu.add_checkbutton(label="See-through glass window", variable=self._glass_window,
                                  command=self.toggle_glass_window)
        menu.add_cascade(label="View", menu=view_menu)

        tools_menu = tk.Menu(menu, tearoff=0)
        tools_menu.add_command(label="Add artist", command=self.add_artist)
        tools_menu.add_command(label="Add album", command=self.add_album)
        tools_menu.add_separator()
        tools_menu.add_command(
            label="Private upload centre",
            command=lambda: self.navigate("Upload Centre"))
        tools_menu.add_command(
            label="Track approval queue",
            command=lambda: self.navigate("Track Vault"))
        tools_menu.add_command(
            label="Artwork quality control",
            command=lambda: self.navigate("Artwork QA"))
        tools_menu.add_command(
            label="WAV visualiser (local)",
            command=self.open_wav_visualizer)
        tools_menu.add_command(
            label="Release calendar",
            command=lambda: self.navigate("Releases"))
        tools_menu.add_command(
            label="Upload release cover",
            command=self.upload_selected_cover)
        tools_menu.add_separator()
        tools_menu.add_command(label="Check for HQ updates", command=self.check_for_updates)
        tools_menu.add_separator()
        tools_menu.add_command(
            label="Management Hall (web)", command=lambda: webbrowser.open(
                "https://jayccreationzz.github.io/unbound-frequency/management.html"))
        tools_menu.add_command(
            label="DistroKid (web)",
            command=lambda: webbrowser.open("https://distrokid.com/mymusic/"))
        menu.add_cascade(label="Tools", menu=tools_menu)

        help_menu = tk.Menu(menu, tearoff=0)
        help_menu.add_command(
            label="About Unbound Frequency HQ", command=lambda: messagebox.showinfo(
                "About Unbound Frequency HQ",
                f"UNBOUND FREQUENCY HQ {VERSION} — Windows\n\n"
                "Private record-label operations with Supabase authentication.\n"
                "Ctrl+1–9 navigates the studio.\n"
                "Audio uploads are private drafts, not DistroKid releases."))
        menu.add_cascade(label="Help", menu=help_menu)
        for m in (menu, file_menu, view_menu, tools_menu, help_menu):
            aero.style_menu(m)
        # Same menus as before, opened from the glass top bar (or F10).
        self._app_menu = menu

    def sign_out(self):
        self._media_keys.stop()
        self.api = API()
        self.artists, self.releases, self.tracks = [], [], []
        self.applications, self.tasks = [], []
        self.covers.clear()
        self.login_screen()

    def refresh(self, finished=None):
        self.status.set("Synchronising private label catalogue…")

        def load():
            artists = self.api.list(
                "uf_managed_artists", "*", {"order": "name.asc"})
            releases = self.api.list(
                "uf_managed_releases", "*", {"order": "title.asc"})
            tracks = self.api.list(
                "uf_master_tracks", "*", {"order": "created_at.desc"})
            applications, tasks = self.refresh_feature_data()
            return artists, releases, tracks, applications, tasks

        def applied(result):
            self._apply_catalogue(result)
            self._sync_covers()
            self._maybe_remind()
            if finished:
                finished()

        self.run_job(load, applied)

    def _apply_catalogue(self, result):
        self.artists, self.releases, self.tracks = result[:3]
        self.covers.hydrate_from_disk(self.releases)
        self.apply_feature_data(result[3:])
        self.artist_box["values"] = [a["name"] for a in self.artists]
        if self.artists and self.artist_var.get() not in self.artist_box["values"]:
            self.artist_box.current(0)
        self.update_releases()

    def update_releases(self):
        artist = next(
            (a for a in self.artists if a["name"] == self.artist_var.get()),
            None)
        names = ["Unassigned"] + [
            r["title"] for r in self.releases
            if artist and r["artist_id"] == artist["id"]]
        self.release_box["values"] = names
        self.release_box.current(0)

    def _sync_covers(self):
        pending = [r for r in self.releases if r.get("cover_path")]
        if not pending or not self.api.token:
            return

        def work():
            loaded = []
            for release in pending:
                path = release.get("cover_path")
                try:
                    signed = self.api.sign_cover(path)
                    link = signed if str(signed).startswith("http") else self.api.BASE + "/storage/v1" + signed
                    response = requests.get(link, timeout=30)
                    response.raise_for_status()
                    image = store_cached_bytes(path, response.content)
                    if image is not None:
                        loaded.append((release["id"], image))
                except Exception:
                    continue
            return loaded

        def done(loaded):
            for release_id, image in loaded:
                self.covers.remember(release_id, image)
            if hasattr(self, "schedule_redraw"):
                self.schedule_redraw()
            if hasattr(self, "refresh_cover_preview"):
                self.refresh_cover_preview()

        def runner():
            loaded = work()
            self.after(0, lambda: done(loaded))

        threading.Thread(target=runner, daemon=True).start()

    def _maybe_remind(self):
        today = __import__("datetime").date.today().isoformat()
        if self.settings.get("last_reminder_date") == today:
            return
        items = upcoming_reminders(
            self.releases,
            lead_days=self.settings.get("distrokid_lead_days", 14),
            horizon_days=self.settings.get("reminder_horizon_days", 10),
        )
        digest = reminder_digest(items)
        if not digest:
            return
        self.settings = save_settings({"last_reminder_date": today})
        windows_toast("Unbound Frequency HQ", digest.split("\n")[0])
        messagebox.showinfo("Release calendar reminders", digest)

    def cover_for_release(self, release):
        artist = next((a for a in self.artists if a.get("id") == (release or {}).get("artist_id")), {})
        return self.covers.resolve(release, artist, (release or {}).get("title"))


if __name__ == "__main__":
    HQ().mainloop()
