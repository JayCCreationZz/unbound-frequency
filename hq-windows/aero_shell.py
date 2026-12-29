"""Aero desktop shell: sidebar, glass content stage and now-playing bar."""
import datetime
import pathlib
import tkinter as tk
import webbrowser

from PIL import Image

import aero
from aero import ACCENT, ACCENT_SOFT, AERO, DIM, FAINT, GOOD, SURFACE, TEXT, glass
from branding import brand_icon

NAV_ICONS = {
    "Dashboard": "home", "Upload Centre": "upload", "Track Vault": "music",
    "Artists": "artist", "Releases": "disc", "Applications": "inbox",
    "Tasks": "tasks", "Release Prep": "send", "Artwork QA": "image",
}
HALL = "https://jayccreationzz.github.io/unbound-frequency/management.html"
GAP, SIDE, BAR = 10, 214, 86


def clock(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


class CanvasValue:
    """Stands in for a tk.Label value that is painted on the canvas."""

    def __init__(self, text="0"):
        self.value = text

    def configure(self, text=None, **_kw):
        if text is not None:
            self.value = str(text)

    config = configure

    def cget(self, _key):
        return self.value


class AeroShell:
    # ------------------------------------------------------------- setup
    def build_shell(self):
        self.stage = tk.Canvas(self, bg=aero.BASE, highlightthickness=0, bd=0)
        self.stage.pack(fill="both", expand=True)
        self.scene = aero.Scene(self.stage)
        self.sidebar = self.stage
        self.workspace = tk.Frame(self.stage, bg=SURFACE)
        self._ws_item = self.stage.create_window(0, 0, window=self.workspace, anchor="nw", state="hidden")
        self._headers = {}
        self._wall_key = None
        self._wall = None
        self._redraw_job = None
        self._featured = None
        self._shelf_offset = 0
        self._now = None
        self._player_items = {}
        self._drag = None
        self._brand = brand_icon().resize((40, 40), Image.LANCZOS)
        self.init_feature_views(self.workspace)
        self.polish_forms(self.workspace)
        self.status.trace_add("write", lambda *_: self._paint_status())
        self.stage.bind("<Configure>", lambda e: self.schedule_redraw(60))
        self._tick_job = self.after(250, self._tick)

    def teardown_shell(self):
        viewer = self._viewer()
        if viewer is not None:
            viewer.close()
        for job in ("_redraw_job", "_tick_job"):
            handle = getattr(self, job, None)
            if handle:
                try:
                    self.after_cancel(handle)
                except tk.TclError:
                    pass
            setattr(self, job, None)
        self.stage = None
        self.views = {}
        self._now = None

    def _live(self):
        stage = getattr(self, "stage", None)
        return stage is not None and bool(stage.winfo_exists())

    def schedule_redraw(self, delay=1):
        if not self._live():
            return
        if self._redraw_job:
            self.after_cancel(self._redraw_job)
        self._redraw_job = self.after(delay, self.redraw)

    # ------------------------------------------------------------- data
    def _artist(self, artist_id):
        return next((a for a in self.artists if a.get("id") == artist_id), None)

    def _release(self, release_id):
        return next((r for r in self.releases if r.get("id") == release_id), None)

    def _featured_item(self):
        """(key, title, artist, subtitle, page, table, record_id) for the hero."""
        items = self._shelf_items()
        if not items:
            return None
        return next((i for i in items if i[0] == self._featured), items[0])

    def _shelf_items(self):
        items = []
        for r in self.releases:
            a = self._artist(r.get("artist_id")) or {}
            stage = str(r.get("status") or "").replace("_", " ").capitalize()
            kind = str(r.get("release_kind") or "release")
            kind = "EP" if kind == "ep" else kind.capitalize()
            sub = " · ".join(x for x in (kind, stage, r.get("planned_date") or "") if x)
            items.append(("r:" + str(r["id"]), r.get("title", ""), a, sub, "Releases", "releases", r["id"]))
        if not items:
            for a in self.artists:
                sub = " · ".join(x for x in (a.get("genre") or "", str(a.get("status") or "").capitalize()) if x)
                items.append(("a:" + str(a["id"]), a.get("name", ""), a, sub, "Artists", "artists", a["id"]))
        return items

    def _item_art(self, item):
        if not item:
            return aero.generated_cover("unbound frequency")
        _key, title, artist, _sub, _page, table, rid = item
        covers = getattr(self, "covers", None)
        if table == "releases":
            release = self._release(rid) or {"id": rid, "title": title, "artist_id": artist.get("id")}
            if covers:
                return covers.resolve(release, artist, title)
            return aero.cover_for(artist, title)
        if covers:
            return covers.resolve(None, artist, title)
        return aero.cover_for(artist, title)

    def _current_art(self):
        if self._now and self._viewer() is not None:
            return self._now["key"], self._now["art"]
        item = self._featured_item()
        if item:
            return item[0] + item[2].get("name", ""), self._item_art(item)
        return None, None

    def _open_record(self, page, table, record_id):
        if table == "vault":
            self.vault_query.set("")
            self.vault_status.set("All")
            self.render_tracks()
        self.navigate(page)
        tree = self.tables.get(table)
        if tree is not None and tree.exists(str(record_id)):
            tree.selection_set(str(record_id))
            tree.see(str(record_id))

    # ------------------------------------------------------------- paint
    def redraw(self):
        self._redraw_job = None
        if not self._live():
            return
        w, h = self.stage.winfo_width(), self.stage.winfo_height()
        if w < 300 or h < 300:
            return
        key, art = self._current_art()
        if self._wall_key != (w, h, key):
            self._wall = aero.backdrop(w, h, art)
            self._wall_key = (w, h, key)
        img = self._wall.copy()
        s = self.scene
        s.begin(img)
        self._player_items = {}

        bottom = h - GAP - BAR
        side = (GAP, GAP, GAP + SIDE, bottom - GAP)
        main = (GAP * 2 + SIDE, GAP, w - GAP, bottom - GAP)
        bar = (GAP, bottom, w - GAP, h - GAP)
        glass(img, side, 18, opacity=150)
        dash = self.active_page == "Dashboard"
        if dash:
            glass(img, main, 18, opacity=120, gloss=30)
        else:
            glass(img, main, 18, opacity=150, gloss=30)
        glass(img, bar, 18, opacity=175, gloss=40, edge=120)

        self._paint_sidebar(side)
        self._paint_topbar(main)
        body = (main[0] + 22, main[1] + 58, main[2] - 22, main[3] - 16)
        if dash:
            self.stage.itemconfigure(self._ws_item, state="hidden")
            self._paint_dashboard(body)
        else:
            title, sub = self._headers.get(self.active_page, (self.active_page, ""))
            short = h < 720
            s.text(body[0] + 4, body[1] + (12 if short else 16), title, 18 if short else 22, "bold",
                   width=body[2] - body[0] - 8)
            s.text(body[0] + 5, body[1] + (38 if short else 48), sub, 10, fill="#c8cfe3",
                   width=body[2] - body[0] - 10)
            inset = (main[0] + 8, body[1] + (54 if short else 68), main[2] - 8, main[3] - 8)
            glass(img, inset, 13, flat=SURFACE, gloss=0, edge=50, drop=False)
            self.stage.coords(self._ws_item, inset[0] + 4, inset[1] + 6)
            self.stage.itemconfigure(self._ws_item, width=inset[2] - inset[0] - 8,
                                     height=inset[3] - inset[1] - 12, state="normal")
        self._paint_player(bar)
        s.commit()
        self._paint_status()
        self._paint_progress()

    def _paint_sidebar(self, box):
        s, img = self.scene, self.scene.img
        x0, y0, x1, y1 = box
        aero.paste(img, self._brand, x0 + 16, y0 + 16)
        s.text(x0 + 66, y0 + 28, "Unbound", 14, "bold")
        s.text(x0 + 66, y0 + 48, "Frequency HQ", 9, "semi", ACCENT_SOFT)
        names = [n for n, _ in self.tab_labels]
        extras = [("WAV Studio", "wave", self.open_wav_visualizer),
                  ("Check updates", "download", self.check_for_updates),
                  ("Sign out", "logout", self.sign_out)]
        avail = (y1 - y0) - 72 - 40
        row = max(28, min(38, avail // (len(names) + len(extras))))

        def entry(y, label, ico, cmd, selected=False, hint=""):
            b = (x0 + 10, y, x1 - 10, y + row - 3)
            rh = row - 3

            def idle(crop, bb):
                if selected:
                    glass(crop, bb, 10, (255, 255, 255), 30, 40, 80, drop=False)
                    crop.alpha_composite(aero.pill(6, rh - 14, "primary", r=3).resize((4, rh - 14)), (3, 7))
                crop.alpha_composite(aero.icon(ico, 17, ACCENT_SOFT if selected else DIM), (14, (rh - 17) // 2))

            def hov(crop, bb):
                glass(crop, bb, 10, (120, 200, 255), 34, 40, 80, drop=False)
                crop.alpha_composite(aero.icon(ico, 17, "#ffffff"), (14, (rh - 17) // 2))
            tag = s.hotspot(b, cmd, idle=idle, hover=idle if selected else hov)
            s.text(b[0] + 42, y + rh / 2, label, 10, "semi" if selected else "normal",
                   TEXT if selected else "#cdd3e6", tags=(tag,))
            if hint:
                s.text(b[2] - 10, y + rh / 2, hint, 8, fill=FAINT, anchor="e", tags=(tag,))

        y = y0 + 74
        for i, name in enumerate(names, 1):
            entry(y, name, NAV_ICONS.get(name, "disc"), lambda p=name: self.navigate(p),
                  name == self.active_page)
            y += row
        ey = max(y + 8, y1 - 12 - row * len(extras))
        if ey - y > 110:
            card = (x0 + 12, ey - 104, x1 - 12, ey - 14)
            glass(img, card, 12, (255, 255, 255), 12, 24, 60, drop=False)
            s.text(card[0] + 12, card[1] + 18, "Release flow", 9, "semi", AERO)
            s.text(card[0] + 12, card[1] + 32, "Import → Review → Approve → Prepare → Distribute",
                   9, fill=DIM, anchor="nw", wrap=card[2] - card[0] - 24)
        for label, ico, cmd in extras:
            entry(ey, label, ico, cmd)
            ey += row

    def _paint_topbar(self, main):
        s, img = self.scene, self.scene.img
        x0, y0, x1, _ = main
        cy = y0 + 32
        sw = 230 if x1 - x0 > 860 else 170
        b = (x0 + 22, cy - 17, x0 + 22 + sw, cy + 17)

        def field(alpha):
            def draw(crop, bb):
                glass(crop, bb, 17, (255, 255, 255), alpha, 26, 80, drop=False)
                crop.alpha_composite(aero.icon("search", 15, DIM), (13, 10))
            return draw
        tag = s.hotspot(b, self.open_quick_switch, idle=field(18), hover=field(34))
        s.text(b[0] + 36, cy, "Go to section", 10, fill=DIM, tags=(tag,))
        if sw > 200:
            s.text(b[2] - 14, cy, "Ctrl+K", 8, fill=FAINT, anchor="e", tags=(tag,))
        s.icon_button(x1 - 38, cy, "menu", self.popup_menu, color=TEXT)
        bw = s.button_width("Sync library", "sync")
        s.button(x1 - 64 - bw, cy - 17, "Sync library", lambda: self.refresh(), ico="sync")
        self._status_box = (b[2] + 18, cy, x1 - 64 - bw - 16)
        self._status_dot = s.text(b[2] + 18, cy, "●", 9, fill=GOOD)
        self._status_item = s.text(b[2] + 34, cy, "", 9, fill="#c8cfe3")

    def _paint_status(self):
        if not self._live() or not hasattr(self, "_status_item"):
            return
        x0, _, x1 = self._status_box
        msg = self.status.get()
        self.stage.itemconfigure(self._status_item, text=self.scene.fit(msg, aero.font(9), max(20, x1 - x0 - 16)))
        self.stage.itemconfigure(self._status_dot, fill=ACCENT if "FAIL" in msg.upper() else GOOD)

    def _paint_dashboard(self, body):
        s, img = self.scene, self.scene.img
        x0, y0, x1, y1 = body
        W, H = x1 - x0, y1 - y0
        compact = H < 560
        hour = datetime.datetime.now().hour
        greet = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
        s.text(x0, y0 + 16, greet, 22 if not compact else 19, "bold")
        open_tasks = sum(t.get("status") != "done" for t in self.tasks)
        n_app = len(self.applications)
        summary = (f"{n_app} application{'' if n_app == 1 else 's'}  ·  "
                   f"{open_tasks} open task{'' if open_tasks == 1 else 's'}")
        if W > 600:
            s.text(x1, y0 + 18, summary, 10, fill="#c8cfe3", anchor="e")
        y = y0 + (44 if compact else 50)

        # Bottom-up budget so everything fits on a laptop screen.
        actions = [("Import recordings", "upload", lambda: self.navigate("Upload Centre"), "primary"),
                   ("WAV visualiser", "wave", self.open_wav_visualizer, "secondary"),
                   ("Review masters", "music", lambda: self.navigate("Track Vault"), "secondary"),
                   ("Release planner", "disc", lambda: self.navigate("Releases"), "secondary"),
                   ("Management Hall", "link", lambda: webbrowser.open(HALL), "ghost"),
                   ("DistroKid", "link", lambda: webbrowser.open("https://distrokid.com/mymusic/"), "ghost")]
        rows, cx, placed = 0, 0, []
        for label, ico, cmd, var in actions:
            bw = s.button_width(label, ico, 9)
            if cx and cx + bw > W:
                rows, cx = rows + 1, 0
            placed.append((cx, rows, label, ico, cmd, var))
            cx += bw + 8
        foot_h = (rows + 1) * 40 + 26
        foot_y = y1 - foot_h + 6

        metric_h = 58 if compact else 68
        free = foot_y - y - metric_h - 24
        hero_h = int(max(140, min(250, free * 0.47)))
        shelf_h = free - hero_h
        if shelf_h < 130:
            hero_h, shelf_h = min(free, 230), 0

        # Hero
        hero = (x0, y, x1, y + hero_h)
        item = self._featured_item()
        art = self._item_art(item) if item else aero.generated_cover("unbound frequency")
        tint = aero.mix(aero.dominant(art), (20, 20, 40), 0.45)
        glass(img, hero, 16, tint, 120, 40, 110)
        # Faint enlarged artwork on the right of the hero.
        if W > 820:
            ghost = aero.rounded(art, (hero_h * 2, hero_h - 2), 16)
            ramp = Image.linear_gradient("L").rotate(90).resize(ghost.size).point(lambda v: v * 110 // 255)
            ghost.putalpha(aero._mul(ghost.getchannel("A"), ramp))
            aero.paste(img, ghost, x1 - ghost.width - 1, y + 1)
        pad = 16
        size = hero_h - pad * 2
        abox = (x0 + pad, y + pad, x0 + pad + size, y + pad + size)
        aero.shadow(img, abox, 14, 10, 160)
        aero.paste(img, aero.rounded(art, size, 14), abox[0], abox[1])
        tx = abox[2] + 24
        tw = x1 - tx - 20
        browse = self._shelf_items()
        if not shelf_h and item and len(browse) > 1:
            idx = browse.index(item)
            tw -= 70
            s.icon_button(x1 - 62, y + 28, "left", lambda: self._feature(browse[idx - 1][0]), 14, "#ffffff", 28)
            s.icon_button(x1 - 28, y + 28, "right",
                          lambda: self._feature(browse[(idx + 1) % len(browse)][0]), 14, "#ffffff", 28)
        mid = y + hero_h / 2 - 6
        if item:
            key, title, artist, sub, page, table, rid = item
            s.text(tx, mid - 50, "IN YOUR CATALOGUE" if table == "releases" else "ON YOUR ROSTER", 8, "bold", "#ffd0dc")
            s.text(tx, mid - 22, title, 24 if hero_h > 170 else 20, "bold", width=tw)
            line = " · ".join(v for v in ((artist.get("name") if table == "releases" else ""), sub) if v)
            s.text(tx, mid + 8, line, 11, fill="#e3e7f5", width=tw)
            bx = tx
            track = self._track_for(table, rid)
            if track is not None:
                bx += s.button(bx, mid + 28, "Listen", lambda t=track: self.play_track(t), "primary", ico="play") + 8
            bx += s.button(bx, mid + 28, "Open", lambda: self._open_record(page, table, rid),
                           "secondary" if track is not None else "primary") + 8
            if table == "releases" and bx + 130 < x1:
                s.button(bx, mid + 28, "Prepare release", lambda: self._prep(rid), ico="send")
        else:
            s.text(tx, mid - 50, "LABEL CONTROL ROOM", 8, "bold", "#ffd0dc")
            s.text(tx, mid - 22, "Your catalogue starts here", 20, "bold", width=tw)
            s.text(tx, mid + 8, "Add an artist or sync your private library.", 11, fill="#e3e7f5", width=tw)
            bx = tx + s.button(tx, mid + 28, "Add artist", lambda: self.add_artist(), "primary", ico="plus") + 8
            s.button(bx, mid + 28, "Sync everything", lambda: self.refresh(), ico="sync")
        y += hero_h + 12

        # Metrics
        metrics = [("ARTISTS", "Artists", "artist", "Artists", "#ff8fab"),
                   ("RELEASES", "Releases", "disc", "Releases", "#7fd6ff"),
                   ("PRIVATE TRACKS", "Private tracks", "music", "Track Vault", "#8be8b8"),
                   ("PENDING REVIEWS", "Pending reviews", "tasks", "Track Vault", "#ffc978")]
        mw = (W - 30) / 4
        for i, (k, label, ico, page, colr) in enumerate(metrics):
            mx = int(x0 + i * (mw + 10))
            b = (mx, y, int(mx + mw), y + metric_h)
            glass(img, b, 12, (255, 255, 255), 16, 30, 70, drop=False)
            orb = metric_h - 20

            def draw(crop, bb, ico=ico, colr=colr, orb=orb, hov=False):
                if hov:
                    glass(crop, bb, 12, (255, 255, 255), 24, 30, 90, drop=False)
                glass(crop, (10, 10, 10 + orb, 10 + orb), 10, colr, 50, 50, 90, drop=False)
                crop.alpha_composite(aero.icon(ico, 18, colr), (10 + (orb - 18) // 2, 10 + (orb - 18) // 2))
            cmd = (self._show_reviews if k == "PENDING REVIEWS" else (lambda p=page: self.navigate(p)))
            tag = s.hotspot(b, cmd, idle=draw, hover=lambda c, bb, d=draw: d(c, bb, hov=True))
            lx = mx + orb + 22
            s.text(lx, y + metric_h * 0.38, self.metric_labels[k].value, 16, "bold", tags=(tag,))
            s.text(lx, y + metric_h * 0.72, label, 9, fill="#c8cfe3", width=mw - orb - 28, tags=(tag,))
        y += metric_h + 12

        # Shelf
        items = self._shelf_items()
        if shelf_h >= 112:
            s.text(x0, y + 12, "Releases" if self.releases else "Artists", 14, "bold")
            cover = int(min(170, shelf_h - 84))
            gap = 16
            count = max(1, (W + gap) // (cover + gap))
            if len(items) >= count > 1:
                gap = min(28, (W - cover * count) / (count - 1))
            self._shelf_offset = max(0, min(self._shelf_offset, max(0, len(items) - count)))
            if len(items) > count:
                s.icon_button(x1 - 48, y + 12, "left", lambda: self._scroll_shelf(-count), 13, box=26)
                s.icon_button(x1 - 14, y + 12, "right", lambda: self._scroll_shelf(count), 13, box=26)
            else:
                tag = s._tag()
                s.text(x1, y + 12, "Show all", 10, "semi", ACCENT_SOFT, anchor="e",
                       tags=(tag,))
                s.hit(tag, lambda: self.navigate("Releases" if self.releases else "Artists"))
            if not items:
                s.text(x0, y + 50, "Releases and artists you add will appear here.", 10, fill=DIM)
            cy = y + 32
            for i, it in enumerate(items[self._shelf_offset:self._shelf_offset + count]):
                cx = int(x0 + i * (cover + gap))
                pic = aero.rounded(self._item_art(it), cover, 12)
                b = (cx, cy, cx + cover, cy + cover)
                aero.shadow(img, b, 12, 6, 120, dy=3)

                def idle(crop, bb, pic=pic):
                    crop.alpha_composite(pic)

                def hov(crop, bb, pic=pic, cover=cover):
                    crop.alpha_composite(pic)
                    glass(crop, bb, 12, (255, 255, 255), 20, 40, 200, drop=False)
                    crop.alpha_composite(aero.pill(36, 36, "primary"), (cover - 46, cover - 46))
                    crop.alpha_composite(aero.icon("disc", 18), (cover - 37, cover - 37))
                tag = s.hotspot(b, lambda k=it[0]: self._feature(k), idle=idle, hover=hov)
                s.text(cx + 2, cy + cover + 14, it[1], 10, "semi", width=cover - 4, tags=(tag,))
                sub = it[2].get("name", "") if it[5] == "releases" else it[3]
                s.text(cx + 2, cy + cover + 32, sub, 9, fill=DIM, width=cover - 4, tags=(tag,))

        for dx, r, label, ico, cmd, var in placed:
            s.button(x0 + dx, foot_y + r * 40, label, cmd, var, h=32, ico=ico, size=9)
        flow = ("Import → Review → Approve → Prepare metadata → Submit via DistroKid.   "
                "Uploading never publishes; masters stay in private storage.")
        if s.measure(flow, aero.font(9)) > W:
            flow = "Import → Review → Approve → Prepare → DistroKid.  Uploading never publishes."
        s.text(x0, y1 - 8, flow, 9, fill="#b9c2da", width=W)

    def _track_for(self, table, rid):
        field = "release_id" if table == "releases" else "artist_id"
        matches = [t for t in self.tracks if t.get(field) == rid]
        return next((t for t in matches if self._is_wav(t)), matches[0] if matches else None)

    @staticmethod
    def _is_wav(track):
        return str(track.get("original_filename") or track.get("storage_path", "")).lower().endswith(".wav")

    def _feature(self, key):
        self._featured = key
        self.schedule_redraw()

    def _scroll_shelf(self, delta):
        self._shelf_offset = max(0, self._shelf_offset + delta)
        self.schedule_redraw()

    def _show_reviews(self):
        self.vault_query.set("")
        self.vault_status.set("review")
        self.render_tracks()
        self.navigate("Track Vault")

    def _prep(self, rid):
        self.navigate("Release Prep")
        for i, r in enumerate(self.releases):
            if r["id"] == rid:
                self.release_prep_box.current(i)

    # ------------------------------------------------------------- player
    def _viewer(self):
        v = getattr(self, "_wav_viewer", None)
        try:
            if v is not None and not v._closing and v.winfo_exists():
                return v
        except tk.TclError:
            pass
        return None

    def attach_player(self, viewer, track=None):
        if track is not None:
            artist = self._artist(track.get("artist_id")) or {}
            release = self._release(track.get("release_id"))
            covers = getattr(self, "covers", None)
            art = (covers.resolve(release, artist, track.get("title", ""))
                   if covers else aero.cover_for(artist, track.get("title", "")))
            self._now = {"key": "t:" + str(track["id"]), "title": track.get("title", ""),
                         "sub": artist.get("name", "Private master"),
                         "art": art, "track": track}
        else:
            name = pathlib.Path(viewer.path).stem
            self._now = {"key": "f:" + name, "title": name, "sub": "Local WAV",
                         "art": aero.generated_cover(name), "track": None}
        viewer.set_now_playing(self._now["title"], self._now["sub"], self._now["art"])
        viewer.volume.set(getattr(self, "_volume", 75))
        viewer.on_close = self._player_closed
        self.schedule_redraw()

    def _player_closed(self):
        self._now = None
        self.schedule_redraw()

    def play_track(self, track, docked=True):
        if not self.tables["vault"].exists(str(track["id"])):
            self.vault_query.set("")
            self.vault_status.set("All")
            self.render_tracks()
        self.tables["vault"].selection_set(str(track["id"]))
        if self._is_wav(track):
            self.visualize_private_wav(docked=docked)
        else:
            self.preview_selected()

    def _skip(self, step):
        wavs = [t for t in self.tracks if self._is_wav(t)]
        current = (self._now or {}).get("track")
        viewer = self._viewer()
        if viewer is not None and (current is None or (step < 0 and viewer._elapsed > 3) or len(wavs) < 2):
            viewer.restart()
            return
        if not wavs:
            self.status.set("No private WAV masters to play yet.")
            return
        ids = [t["id"] for t in wavs]
        idx = (ids.index(current["id"]) + step) % len(wavs) if current and current["id"] in ids else 0
        self.play_track(wavs[idx])

    def _toggle(self):
        viewer = self._viewer()
        if viewer is not None:
            viewer.toggle_play()
            self._paint_progress()
            return
        sel = self.tables["vault"].selection() if "vault" in self.tables else ()
        track = next((t for t in self.tracks if sel and str(t["id"]) == sel[0]), None)
        if track is not None and self._is_wav(track):
            self.play_track(track)
        else:
            self.open_wav_visualizer(docked=True)

    def _stop(self):
        v = self._viewer()
        if v is not None:
            v.stop()

    def _close_player(self):
        v = self._viewer()
        if v is not None:
            v.close()

    def _expand(self):
        v = self._viewer()
        if v is not None:
            v.restore()
        else:
            self.open_wav_visualizer()

    def _paint_player(self, bar):
        s, img, c = self.scene, self.scene.img, self.stage
        x0, y0, x1, y1 = bar
        cy = (y0 + y1) // 2
        W = x1 - x0
        now = self._now if self._viewer() is not None else None
        art = now["art"] if now else aero.generated_cover("unbound frequency")
        aero.paste(img, aero.rounded(art, 58, 10), x0 + 14, cy - 29)
        side_w = int(min(300, W * 0.25))
        s.text(x0 + 86, cy - 10, now["title"] if now else "Nothing playing", 11, "semi", width=side_w - 90)
        s.text(x0 + 86, cy + 11, now["sub"] if now else "Press play to open a WAV", 9, fill=DIM, width=side_w - 90)

        mid = (x0 + x1) // 2
        ty = cy - 12
        s.icon_button(mid - 52, ty, "prev", lambda: self._skip(-1))
        s.icon_button(mid + 52, ty, "next", lambda: self._skip(1))
        s.icon_button(mid + 92, ty, "stop", self._stop, 15)
        s.icon_button(mid - 92, ty, "wave", self.open_wav_visualizer, 16)

        box = (mid - 20, ty - 20, mid + 20, ty + 20)
        aero.shadow(img, box, 20, 8, 150, ACCENT, dy=0)
        sprites = {}
        for name in ("play", "pause"):
            for st in ("normal", "hover"):
                def draw(crop, bb, name=name, st=st):
                    crop.alpha_composite(aero.pill(40, 40, "primary", st))
                    crop.alpha_composite(aero.icon(name, 18), (12 if name == "play" else 11, 11))
                sprites[(name, st)] = s._sprite(box, draw)
        tag = s._tag()
        item = c.create_image(box[0], box[1], image=sprites[("play", "normal")], anchor="nw", tags=("ui", tag))
        self._player_items.update(play=item, sprites=sprites, hover=False)

        def hov(v):
            self._player_items["hover"] = v
            self._paint_progress()
        s.hit(tag, self._toggle, lambda: hov(True), lambda: hov(False))

        span = int(min(460, W - 2 * side_w - 120))
        px0, px1, py = mid - span // 2, mid + span // 2, cy + 24
        self._slider("seek", px0, px1, py, ACCENT, self._seek)
        self._player_items["t0"] = s.text(px0 - 10, py, "0:00", 8, fill=DIM, anchor="e")
        self._player_items["t1"] = s.text(px1 + 10, py, "0:00", 8, fill=DIM)

        rx = x1 - 30
        s.icon_button(rx, cy - 8, "expand", self._expand, 16)
        if now:
            s.icon_button(rx - 34, cy - 8, "close", self._close_player, 15)
        vx1 = rx - (62 if now else 28)
        vx0 = vx1 - (100 if W > 1100 else 70)
        aero.paste(img, aero.icon("volume", 17, DIM), vx0 - 26, cy - 16)
        self._slider("vol", vx0, vx1, cy - 8, AERO, self._set_volume, live=True)
        s.text(x1 - 18, cy + 24, "Private vault · no auto-publishing", 8, fill=FAINT, anchor="e")

    def _slider(self, name, x0, x1, y, color, command, live=False):
        s, c = self.scene, self.stage
        tag = s._tag()
        tags = ("ui", tag)
        # Wide invisible-ish hit strip.
        strip = s._sprite((x0 - 6, y - 9, x1 + 6, y + 9), lambda crop, b: None)
        c.create_image(x0 - 6, y - 9, image=strip, anchor="nw", tags=tags)
        c.create_line(x0, y, x1, y, fill="#454c66", width=4, capstyle="round", tags=tags)
        fill = c.create_line(x0, y, x0, y, fill=color, width=4, capstyle="round", tags=tags)
        knob = c.create_oval(x0 - 6, y - 6, x0 + 6, y + 6, fill="#ffffff", outline=color, width=2, tags=tags)
        self._player_items[name] = (x0, x1, y, fill, knob)

        def frac(e):
            return max(0.0, min(1.0, (e.x - x0) / max(1, x1 - x0)))

        def move(e):
            self._drag = name
            self._slide(name, frac(e))
            if live:
                command(frac(e))

        def done(e):
            self._drag = None
            command(frac(e))
            self._paint_progress()
        c.tag_bind(tag, "<ButtonPress-1>", move)
        c.tag_bind(tag, "<B1-Motion>", move)
        c.tag_bind(tag, "<ButtonRelease-1>", done)

    def _slide(self, name, f):
        x0, x1, y, fill, knob = self._player_items[name]
        x = x0 + (x1 - x0) * max(0.0, min(1.0, f))
        self.stage.coords(fill, x0, y, x, y)
        self.stage.coords(knob, x - 6, y - 6, x + 6, y + 6)

    def _seek(self, f):
        v = self._viewer()
        if v is not None:
            v.seek(f)

    def _set_volume(self, f):
        self._volume = f * 100
        v = self._viewer()
        if v is not None:
            v.volume.set(self._volume)
            v._set_volume(f)

    def _paint_progress(self):
        p = getattr(self, "_player_items", None)
        if not p or "vol" not in p or not self._live():
            return
        v = self._viewer()
        playing = bool(v and v._playing)
        self.stage.itemconfigure(p["play"], image=p["sprites"][("pause" if playing else "play",
                                                                "hover" if p["hover"] else "normal")])
        cur, dur = (v._elapsed, v.analysis.duration) if v else (0, 0)
        self.stage.itemconfigure(p["t0"], text=clock(cur))
        self.stage.itemconfigure(p["t1"], text=clock(dur))
        if self._drag != "seek":
            self._slide("seek", cur / dur if dur else 0)
        if v is not None:
            self._volume = v.volume.get()
        if self._drag != "vol":
            self._slide("vol", getattr(self, "_volume", 75) / 100)

    def _tick(self):
        if not self._live():
            return
        self._paint_progress()
        self._tick_job = self.after(250, self._tick)
