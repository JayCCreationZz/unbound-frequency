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

URL = "https://pljvovvcfeacrncdhzev.supabase.co"
PUB = "sb_publishable_zlc0xO4dOu2TKI9jl-WQpw_iwKbuN2n"
PROJECT = "pljvovvcfeacrncdhzev"
BUCKET = "uf-private-masters"
FORMATS = {".wav": "audio/wav", ".flac": "audio/flac", ".mp3": "audio/mpeg", ".aiff": "audio/aiff", ".aif": "audio/aiff", ".m4a": "audio/mp4"}
BG, PANEL, TEXT, DIM, ACCENT = "#0d0912", "#211629", "#f7edf9", "#c1aecb", "#bd7add"


class API:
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
        response = requests.post(URL + "/auth/v1/token?grant_type=refresh_token",
                                 headers={"apikey": PUB, "Content-Type": "application/json"},
                                 json={"refresh_token": self.refresh_token}, timeout=25)
        response.raise_for_status()
        session = response.json()
        self.token = session["access_token"]
        self.refresh_token = session.get("refresh_token", self.refresh_token)

    def login(self, email, password):
        response = requests.post(URL + "/auth/v1/token?grant_type=password",
                                 headers={"apikey": PUB, "Content-Type": "application/json"},
                                 json={"email": email, "password": password}, timeout=25)
        if not response.ok:
            raise RuntimeError("Sign-in rejected. Check the email/password and your account's password setup.")
        session = response.json()
        token = session["access_token"]
        user_id = session["user"]["id"]
        r = requests.get(URL + "/rest/v1/uf_staff", headers={
            "apikey": PUB, "Authorization": "Bearer " + token},
            params={"select": "role", "user_id": "eq." + user_id}, timeout=25)
        r.raise_for_status()
        roles = r.json()
        if not roles:
            raise PermissionError("This account is not authorised as Unbound Frequency staff.")
        self.token, self.refresh_token = token, session.get("refresh_token", "")
        self.user_id, self.role = user_id, roles[0]["role"]

    def list(self, table, fields="*", params=None):
        args = {"select": fields, "limit": "500"}
        args.update(params or {})
        return self.request("GET", "/rest/v1/" + table, params=args)

    def add_track(self, payload):
        return self.request("POST", "/rest/v1/uf_master_tracks",
                            json=payload, headers=None)  # see request() for standard headers

    def sign_audio(self, path):
        encoded = requests.utils.quote(path, safe="/")
        return self.request("POST", f"/storage/v1/object/sign/{BUCKET}/{encoded}",
                            json={"expiresIn": 120})["signedURL"]


class HQ(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("UNBOUND FREQUENCY HQ  |  Windows")
        self.geometry("1060x745")
        self.minsize(870, 600)
        self.configure(bg=BG)
        self.api = API()
        self.artists, self.releases, self.tracks = [], [], []
        self.file_path = ""
        self.busy = False
        self._style()
        self.login_screen()

    def _style(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure("Treeview", background=PANEL, foreground=TEXT, fieldbackground=PANEL, rowheight=29,
                     bordercolor=ACCENT, font=("Segoe UI", 10))
        st.configure("Treeview.Heading", background="#3e284a", foreground=TEXT, font=("Segoe UI", 10, "bold"))
        st.map("Treeview", background=[("selected", "#613677")])
        st.configure("TCombobox", padding=7, fieldbackground="#f6f1f7", foreground="#160b1b")

    def label(self, parent, value, size=11, bold=False, color=TEXT):
        return tk.Label(parent, text=value, bg=parent.cget("bg"), fg=color,
                        font=("Segoe UI", size, "bold" if bold else "normal"), anchor="w")

    def button(self, parent, title, action):
        return tk.Button(parent, text=title, command=action, bg=ACCENT, fg="#14091b",
                         activebackground="#e7aff4", bd=0, relief="flat", cursor="hand2",
                         font=("Segoe UI", 10, "bold"), padx=17, pady=11)

    def clear(self):
        for child in self.winfo_children():
            child.destroy()

    def run_job(self, job, finished=None):
        if self.busy:
            return
        self.busy = True
        def work():
            try:
                result = job()
                self.after(0, lambda: self._complete(result, finished))
            except Exception as exc:
                msg = str(exc)
                self.after(0, lambda: self._fail(msg))
        threading.Thread(target=work, daemon=True).start()

    def _complete(self, result, finished):
        self.busy = False
        if finished:
            finished(result)

    def _fail(self, error):
        self.busy = False
        self.status.set(error)
        messagebox.showerror("Unbound Frequency HQ", error)

    def login_screen(self):
        self.clear()
        self.status = tk.StringVar(value="Your recordings remain private in Supabase.")
        panel = tk.Frame(self, bg=PANEL, padx=48, pady=35)
        panel.place(relx=.5, rely=.47, anchor="center", width=560)
        self.label(panel, "UNBOUND / FREQUENCY", 33, True).pack(fill="x")
        self.label(panel, "HQ FOR WINDOWS · PRIVATE LABEL ACCESS", 12, True, ACCENT).pack(fill="x", pady=(0, 25))
        self.label(panel, "Staff email").pack(fill="x")
        self.email = tk.Entry(panel, font=("Segoe UI", 12), bd=0)
        self.email.pack(fill="x", ipady=10, pady=(4, 12))
        self.label(panel, "Password").pack(fill="x")
        self.password = tk.Entry(panel, show="•", font=("Segoe UI", 12), bd=0)
        self.password.pack(fill="x", ipady=10, pady=(4, 16))
        self.button(panel, "SIGN IN TO HQ", self.sign_in).pack(fill="x")
        self.label(panel, "Use the password set for your Supabase staff account. \n"
                   "Magic-link login remains available through the web Management Hall.", 10, color=DIM).pack(fill="x", pady=(18, 10))
        tk.Label(self, textvariable=self.status, bg=BG, fg="#eabcf4",
                 wraplength=750, font=("Segoe UI", 10)).pack(side="bottom", pady=25)

    def sign_in(self):
        email, password = self.email.get().strip(), self.password.get()
        if not email or not password:
            return messagebox.showwarning("Sign in", "Enter both your staff email and password.")
        self.status.set("Authenticating and checking your staff role…")
        self.run_job(lambda: self.api.login(email, password), lambda _: self.load_workspace())

    def load_workspace(self):
        self.clear()
        self.status = tk.StringVar(value=f"Connected to the Unbound Frequency private database · {self.api.role.upper()}")
        bar = tk.Frame(self, bg="#170e20", padx=22, pady=17)
        bar.pack(fill="x")
        self.label(bar, "UNBOUND FREQUENCY  /  HQ", 26, True).pack(side="left")
        self.button(bar, "SIGN OUT", self.sign_out).pack(side="right", padx=5)
        self.button(bar, "REFRESH LIBRARY", self.refresh).pack(side="right")
        self.label(self, "PRIVATE TRACK VAULT  |  No releases are published by uploading here", 11, True, ACCENT).pack(fill="x", padx=24, pady=(15, 6))
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=23)
        left = tk.Frame(body, bg=PANEL, padx=18, pady=16)
        left.pack(side="left", fill="y", padx=(0, 15))
        right = tk.Frame(body, bg=BG)
        right.pack(side="right", fill="both", expand=True)
        self.label(left, "UPLOAD A MASTER", 20, True).pack(fill="x")
        self.label(left, "Artist", 10).pack(fill="x", pady=(18, 5))
        self.artist_var = tk.StringVar()
        self.artist_box = ttk.Combobox(left, textvariable=self.artist_var, state="readonly", width=30)
        self.artist_box.pack(fill="x")
        self.artist_box.bind("<<ComboboxSelected>>", lambda _: self.update_releases())
        self.label(left, "Release / Project", 10).pack(fill="x", pady=(18, 5))
        self.release_var = tk.StringVar()
        self.release_box = ttk.Combobox(left, textvariable=self.release_var, state="readonly", width=30)
        self.release_box.pack(fill="x")
        self.label(left, "Track title", 10).pack(fill="x", pady=(18, 5))
        self.track_title = tk.Entry(left, width=32, font=("Segoe UI", 11))
        self.track_title.pack(fill="x", ipady=8)
        self.label(left, "Audio file · WAV / FLAC / MP3 / AIFF / M4A", 9, color=DIM).pack(fill="x", pady=(18, 5))
        self.button(left, "CHOOSE AUDIO FILE", self.choose_file).pack(fill="x")
        self.file_text = self.label(left, "No audio selected", 9, color=DIM)
        self.file_text.configure(wraplength=265, justify="left")
        self.file_text.pack(fill="x", pady=(7, 17))
        self.button(left, "UPLOAD TO PRIVATE VAULT", self.start_upload).pack(fill="x")
        self.label(left, "Owner/editor uploads only. Your master stays private; \n"
                   "use DistroKid for official distribution.", 9, color=DIM).pack(fill="x", pady=(17, 0))
        self.label(right, "TRACK LIBRARY", 20, True).pack(fill="x")
        self.table = ttk.Treeview(right, columns=("artist", "title", "approval", "format", "size"), show="headings")
        for column, title, width in [("artist", "Artist", 155), ("title", "Track", 190), ("approval", "Status", 90),
                                     ("format", "Format", 70), ("size", "MB", 65)]:
            self.table.heading(column, text=title)
            self.table.column(column, width=width, minwidth=55)
        self.table.pack(fill="both", expand=True, pady=(9, 12))
        self.button(right, "LISTEN TO SELECTED MASTER (TEMPORARY PRIVATE LINK)", self.preview).pack(fill="x")
        tk.Label(self, textvariable=self.status, bg=BG, fg="#e4bae9", anchor="w",
                 font=("Segoe UI", 10), wraplength=900).pack(fill="x", padx=24, pady=13)
        self.refresh()

    def sign_out(self):
        self.api = API()
        self.artists, self.releases, self.tracks = [], [], []
        self.login_screen()

    def refresh(self):
        self.status.set("Loading private roster and track catalogue…")
        def load():
            return (
                self.api.list("uf_managed_artists", "id,name,status", {"order": "name.asc"}),
                self.api.list("uf_managed_releases", "id,artist_id,title,status", {"order": "title.asc"}),
                self.api.list("uf_master_tracks", "id,artist_id,title,approval,mime_type,file_size,storage_path", {"order": "created_at.desc"}),
            )
        self.run_job(load, self._apply_catalogue)

    def _apply_catalogue(self, data):
        self.artists, self.releases, self.tracks = data
        self.artist_box["values"] = [a["name"] for a in self.artists]
        if self.artists and self.artist_var.get() not in self.artist_box["values"]:
            self.artist_box.current(0)
        self.update_releases()
        for item in self.table.get_children():
            self.table.delete(item)
        lookup = {a["id"]: a["name"] for a in self.artists}
        for t in self.tracks:
            self.table.insert("", "end", iid=t["id"], values=(
                lookup.get(t["artist_id"], "Unknown artist"), t["title"], t["approval"],
                t["mime_type"].split("/")[-1], f'{t["file_size"] / 1048576:.1f}'))
        self.status.set(f"Connected · {len(self.artists)} artists · {len(self.releases)} releases · {len(self.tracks)} private tracks")

    def update_releases(self):
        artist = next((a for a in self.artists if a["name"] == self.artist_var.get()), None)
        options = ["Unassigned"] + [r["title"] for r in self.releases if artist and r["artist_id"] == artist["id"]]
        self.release_box["values"] = options
        self.release_box.current(0)

    def choose_file(self):
        path = filedialog.askopenfilename(title="Select Unbound Frequency master",
                                          filetypes=[("Audio files", "*.wav *.flac *.mp3 *.aiff *.aif *.m4a"), ("All files", "*.*")])
        if path:
            self.file_path = path
            self.file_text.config(text=os.path.basename(path))
            if not self.track_title.get():
                self.track_title.insert(0, pathlib.Path(path).stem)

    def start_upload(self):
        if self.api.role not in ("owner", "editor"):
            return messagebox.showerror("Access denied", "Your staff role cannot upload masters.")
        if not self.file_path or not os.path.isfile(self.file_path):
            return messagebox.showwarning("Missing file", "Choose an existing audio file.")
        title = self.track_title.get().strip()
        if not title:
            return messagebox.showwarning("Missing track title", "Enter a track title.")
        if len(title) > 250:
            return messagebox.showwarning("Track title", "Track title must be 250 characters or shorter.")
        artist = next((a for a in self.artists if a["name"] == self.artist_var.get()), None)
        if not artist:
            return messagebox.showwarning("Artist", "Select an artist.")
        ext = pathlib.Path(self.file_path).suffix.lower()
        if ext not in FORMATS:
            return messagebox.showwarning("Unsupported format", "Choose a WAV, FLAC, MP3, AIFF or M4A recording.")
        release = next((r for r in self.releases if r["title"] == self.release_var.get()
                        and r["artist_id"] == artist["id"]), None)
        path = self.file_path
        size = os.path.getsize(path)
        if size <= 0:
            return messagebox.showerror("Empty recording", "The file is empty.")
        self.status.set("Uploading an authorised recording using encrypted resumable transfer…")
        def upload():
            remote = f'tracks/{artist["id"]}/{uuid.uuid4().hex}{ext}'
            # Supabase Storage's TUS endpoint requires 6 MiB upload chunks.
            tus = tus_client.TusClient(f"https://{PROJECT}.storage.supabase.co/storage/v1/upload/resumable",
                        headers={"Authorization": f"Bearer {self.api.token}", "apikey": PUB})
            with open(path, "rb") as file:
                uploader = tus.uploader(file_stream=file, chunk_size=6 * 1024 * 1024,
                     metadata={"bucketName": BUCKET, "objectName": remote,
                               "contentType": FORMATS[ext], "cacheControl": "0"})
                uploader.upload()
            payload = {"artist_id": artist["id"], "release_id": release["id"] if release else None,
                       "title": title, "storage_path": remote, "original_filename": os.path.basename(path),
                       "mime_type": FORMATS[ext], "file_size": size, "approval": "draft"}
            return self.api.request("POST", "/rest/v1/uf_master_tracks",
                                    json=payload, params={"select": "id"},
                                    # Supabase returns created row with Prefer representation.
                                    )
        def done(_):
            self.status.set("Private master uploaded. It has NOT been released or published.")
            self.file_path = ""
            self.file_text.config(text="No audio selected")
            self.refresh()
        self.run_job(upload, done)

    def preview(self):
        selection = self.table.selection()
        if not selection:
            return messagebox.showinfo("Choose track", "Select a private recording first.")
        record = next((x for x in self.tracks if x["id"] == selection[0]), None)
        if not record:
            return
        self.status.set("Generating short-lived private listening link…")
        def do():
            return self.api.sign_audio(record["storage_path"])
        def done(link):
            final = link if link.startswith("http") else URL + "/storage/v1" + link
            webbrowser.open(final)
            self.status.set("Opened a temporary private playback URL. Do not share the link.")
        self.run_job(do, done)


if __name__ == "__main__":
    HQ().mainloop()
