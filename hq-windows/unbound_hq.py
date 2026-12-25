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
from PIL import ImageTk

URL = "https://pljvovvcfeacrncdhzev.supabase.co"
PUB = "sb_publishable_zlc0xO4dOu2TKI9jl-WQpw_iwKbuN2n"
PROJECT = "pljvovvcfeacrncdhzev"
BUCKET = "uf-private-masters"
FORMATS = {
    ".wav": "audio/wav", ".flac": "audio/flac", ".mp3": "audio/mpeg",
    ".aiff": "audio/aiff", ".aif": "audio/aiff", ".m4a": "audio/mp4",
}
BG, PANEL, TEXT, DIM, ACCENT = (
    "#0d0912", "#211629", "#f7edf9", "#c1aecb", "#bd7add",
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


class HQ(HQFeatures, tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("UNBOUND FREQUENCY HQ 2.5 | Windows")
        self.geometry("980x690")
        self.minsize(960, 630)
        self.configure(bg=BG)
        self._uf_icon = ImageTk.PhotoImage(brand_icon())
        self.iconphoto(True, self._uf_icon)
        self.api = API()
        self.FORMATS = FORMATS
        self.artists, self.releases, self.tracks = [], [], []
        self.applications, self.tasks = [], []
        self.file_path = ""
        self.busy = False
        self._style()
        self.login_screen()

    def _style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", background="#17121f", foreground=TEXT,
                        fieldbackground="#17121f", rowheight=38, borderwidth=0,
                        font=("Segoe UI", 10))
        style.configure("Treeview.Heading", background="#30213c", foreground="#e9d8f1",
                        padding=(12, 12), font=("Segoe UI", 10, "bold"),
                        relief="flat")
        style.map("Treeview", background=[("selected", "#583269")],
                  foreground=[("selected", "#ffffff")])
        style.configure("TCombobox", padding=9, font=("Segoe UI", 10),
                        fieldbackground="#eee8f2", foreground="#1d1526",
                        bordercolor="#594569", lightcolor="#594569",
                        darkcolor="#594569", arrowcolor="#583568")
        style.map("TCombobox",
                  fieldbackground=[("readonly", "#eee8f2")],
                  foreground=[("readonly", "#1d1526")])
        style.configure("Vertical.TScrollbar", background="#352340",
                        troughcolor="#15101a", borderwidth=0,
                        arrowcolor="#d4b0e4")
        style.configure("Studio.Treeview", background="#17131e",
                        fieldbackground="#17131e", foreground="#f4ecf6",
                        rowheight=41, borderwidth=0, font=("Segoe UI", 10))
        style.configure("Studio.Treeview.Heading", background="#30233a",
                        foreground="#e4d0ed", relief="flat",
                        padding=(13, 13), font=("Segoe UI", 10, "bold"))
        style.map("Studio.Treeview", background=[("selected", "#633777")],
                  foreground=[("selected", "#ffffff")])
        style.configure("Studio.Horizontal.TProgressbar", troughcolor="#261b31",
                        background=ACCENT, borderwidth=0, thickness=9)

    def label(self, parent, value, size=11, bold=False, color=TEXT):
        return tk.Label(parent, text=value, bg=parent.cget("bg"), fg=color,
                        font=("Segoe UI", size, "bold" if bold else "normal"),
                        anchor="w")

    def button(self, parent, title, action, variant="primary"):
        """Accessible visual hierarchy with hover/focus feedback."""
        palette = {
            "primary": ("#d4a5ef", "#190d22", "#e6c1ff", "#100a18"),
            "secondary": ("#32213e", "#f3e7f7", "#49305a", "#ffffff"),
            "ghost": ("#18121f", "#cdbcd4", "#382448", "#ffffff"),
            "danger": ("#542237", "#ffe3ed", "#75314c", "#ffffff"),
        }
        bg, fg, hover, hot_fg = palette.get(variant, palette["primary"])
        btn = tk.Button(parent, text=title, command=action, bg=bg, fg=fg,
                        activebackground=hover, activeforeground=hot_fg,
                        bd=0, relief="flat", cursor="hand2",
                        font=("Segoe UI", 10, "bold"), padx=17, pady=11,
                        highlightthickness=2, highlightbackground=bg,
                        highlightcolor="#efd8fc", takefocus=True)
        btn.bind("<Enter>", lambda _e: btn.configure(bg=hover, fg=hot_fg))
        btn.bind("<Leave>", lambda _e: btn.configure(bg=bg, fg=fg))
        return btn

    def polish_forms(self, widget):
        """Keep Win32 form fields consistent with the dark studio theme."""
        for child in widget.winfo_children():
            if isinstance(child, ttk.Entry):
                # ttk widgets use ttk.Style and do not accept classic Tk -bg/-fg.
                pass
            elif isinstance(child, tk.Entry):
                child.configure(
                    bg="#120e19", fg="#f6eaf7",
                    insertbackground="#ffffff", relief="flat",
                    highlightthickness=1,
                    highlightbackground="#604575",
                    highlightcolor="#d1a0ea")
            elif isinstance(child, tk.Text):
                child.configure(bg="#120e19", fg="#f6eaf7",
                                insertbackground="#ffffff",
                                relief="flat", padx=9, pady=9)
            self.polish_forms(child)

    def clear(self):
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
        self.clear()
        self.status = tk.StringVar(value="SECURE SIGN-IN  /  PRIVATE LABEL OPERATIONS")
        outer = tk.Frame(self, bg=BG)
        outer.pack(fill="both", expand=True)
        panel = tk.Frame(outer, bg="#1b1323", padx=47, pady=37,
                         highlightthickness=1, highlightbackground="#684476")
        panel.place(relx=.5, rely=.48, anchor="center", width=590)
        self.label(panel, "UNBOUND  /  FREQUENCY", 32, True).pack(
            fill="x", pady=(0, 4))
        self.label(panel, "HQ STUDIO  2.1   •   WINDOWS DESKTOP",
                   11, True, "#d5a4e9").pack(fill="x", pady=(0, 22))
        tk.Frame(panel, height=2, bg="#86519f").pack(fill="x", pady=(0, 21))
        self.label(panel, "SIGN IN TO YOUR CONTROL ROOM",
                   17, True).pack(fill="x", pady=(0, 17))
        self.label(panel, "STAFF EMAIL", 10, True, "#d6c1df").pack(fill="x")
        self.email = tk.Entry(panel, font=("Segoe UI", 12), bd=0, relief="flat",
                              bg="#0e0a13", fg="#ffffff", insertbackground="#ffffff",
                              highlightthickness=1, highlightbackground="#634378",
                              highlightcolor="#d7a2ee")
        self.email.pack(fill="x", ipady=11, pady=(7, 15))
        self.label(panel, "PASSWORD", 10, True, "#d6c1df").pack(fill="x")
        self.password = tk.Entry(panel, show="•", font=("Segoe UI", 12),
                                 bd=0, relief="flat", bg="#0e0a13", fg="#ffffff",
                                 insertbackground="#ffffff", highlightthickness=1,
                                 highlightbackground="#634378",
                                 highlightcolor="#d7a2ee")
        self.password.pack(fill="x", ipady=11, pady=(7, 18))
        self.password.bind("<Return>", lambda _e: self.sign_in())
        self.email.bind("<Return>", lambda _e: self.password.focus_set())
        self.button(panel, "ENTER THE MANAGEMENT HALL  →",
                    self.sign_in).pack(fill="x")
        self.label(
            panel, "Private Supabase authentication. Your unreleased recordings "
                   "stay protected by staff roles and storage permissions.",
            10, color="#c0aacc").pack(fill="x", pady=(20, 0))
        actions = tk.Frame(panel, bg="#1b1323")
        actions.pack(fill="x", pady=(17, 0))
        self.button(actions, "OPEN WEB MANAGEMENT HALL",
                    lambda: __import__("webbrowser").open(
                        "https://jayccreationzz.github.io/unbound-frequency/management.html"),
                    "ghost").pack(fill="x")
        tk.Label(outer, textvariable=self.status, bg=BG, fg="#d1b1dc",
                 font=("Segoe UI", 10), wraplength=900).pack(
                     side="bottom", pady=20)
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
        self.status = tk.StringVar(value=f"SECURE CONNECTION  /  {self.api.role.upper()}")
        # Fit the control room to a Windows laptop as well as large monitors.
        width = min(1420, max(980, self.winfo_screenwidth() - 70))
        height = min(860, max(650, self.winfo_screenheight() - 85))
        self.geometry(f"{width}x{height}")
        top = tk.Frame(self, bg="#14101b", height=88, padx=28, pady=16)
        top.pack(fill="x")
        brand = tk.Frame(top, bg="#14101b")
        brand.pack(side="left", fill="y")
        self._header_icon = ImageTk.PhotoImage(
            brand_icon().resize((58, 58)))
        tk.Label(brand, image=self._header_icon, bg="#14101b",
                 borderwidth=0).pack(side="left", padx=(0, 16))
        nameplate = tk.Frame(brand, bg="#14101b")
        nameplate.pack(side="left")
        self.label(nameplate, "UNBOUND FREQUENCY", 21, True).pack(anchor="w")
        self.label(nameplate, "LABEL OPERATIONS  /  HQ 2.5", 10, True,
                   "#c58ddc").pack(anchor="w", pady=(1, 0))
        self.button(top, "SIGN OUT", self.sign_out, "ghost").pack(side="right", padx=(9, 0))
        self.button(top, "SYNC LIBRARY", self.refresh, "secondary").pack(side="right")
        self.button(top, "WAV STUDIO", self.open_wav_visualizer,
                    "secondary").pack(side="right", padx=(0, 9))
        self.button(top, "CHECK UPDATES", self.check_for_updates,
                    "secondary").pack(side="right", padx=(0, 9))
        self.button(top, "QUICK SWITCH  Ctrl+K", self.open_quick_switch,
                    "ghost").pack(side="right", padx=(0, 9))
        tk.Frame(self, bg="#6d427f", height=1).pack(fill="x")
        shell = tk.Frame(self, bg=BG)
        shell.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(shell, bg="#16101e", width=248, padx=14, pady=19)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        self.workspace = tk.Frame(shell, bg=BG)
        self.workspace.pack(side="left", fill="both", expand=True)
        self.init_feature_views(self.workspace)
        self.polish_forms(self.workspace)
        self.install_menu()
        self.bind_all("<Control-k>", self.open_quick_switch)
        self.bind_all("<Control-K>", self.open_quick_switch)
        footer = tk.Frame(self, bg="#140f1b", padx=22, pady=11)
        footer.pack(fill="x")
        tk.Label(footer, text="●", bg="#140f1b", fg="#91d7b5",
                 font=("Segoe UI", 13)).pack(side="left")
        tk.Label(footer, textvariable=self.status, bg="#140f1b",
                 fg="#d7c6df", anchor="w", font=("Segoe UI", 10)).pack(
                     side="left", fill="x", expand=True, padx=10)
        self.label(footer, "PRIVATE VAULT  •  NO AUTO-PUBLISHING", 9, True,
                   "#b7a2bf").pack(side="right")
        self.refresh()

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
        dialog.configure(bg="#1e1728")
        dialog.geometry("510x430")
        dialog.transient(self)
        dialog.grab_set()
        dialog.bind("<Escape>", lambda _e: dialog.destroy())
        wrapper = tk.Frame(dialog, bg="#1e1728", padx=24, pady=22)
        wrapper.pack(fill="both", expand=True)
        self.label(wrapper, "GO TO SECTION", 17, True).pack(fill="x")
        self.label(wrapper, "Type a section name, then press Enter.", 10,
                   "#c8b3d3").pack(fill="x", pady=(3, 14))
        query = tk.StringVar()
        search = tk.Entry(wrapper, textvariable=query, font=("Segoe UI", 12),
                          bg="#100c17", fg="#ffffff",
                          insertbackground="#ffffff", relief="flat",
                          highlightthickness=1, highlightbackground="#715083",
                          highlightcolor="#d8a6e8")
        search.pack(fill="x", ipady=10)
        listing = tk.Listbox(wrapper, bg="#130f1b", fg="#e9deed",
                             selectbackground="#603872", selectforeground="#fff",
                             relief="flat", bd=0, highlightthickness=0,
                             font=("Segoe UI", 11), activestyle="none")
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
        menu = tk.Menu(self)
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
        self.config(menu=menu)

    def sign_out(self):
        self.api = API()
        self.artists, self.releases, self.tracks = [], [], []
        self.applications, self.tasks = [], []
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
            if finished:
                finished()

        self.run_job(load, applied)

    def _apply_catalogue(self, result):
        self.artists, self.releases, self.tracks = result[:3]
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


if __name__ == "__main__":
    HQ().mainloop()
