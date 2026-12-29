"""Unbound Frequency HQ 3.0 — PySide6 desktop studio."""
import datetime
import json
import pathlib
import sys
import tempfile
import threading
import webbrowser

import requests
from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, Signal, QObject
from PySide6.QtGui import QAction, QColor, QPainter, QPixmap, QKeySequence, QShortcut, QIcon
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QStackedWidget, QTableWidget, QTableWidgetItem, QComboBox, QListWidget,
    QFileDialog, QMessageBox, QDialog, QFormLayout, QTextEdit, QProgressBar, QSlider,
    QHeaderView, QAbstractItemView, QCheckBox, QSpinBox, QDoubleSpinBox, QGraphicsOpacityEffect,
    QScrollArea, QFrame, QSizePolicy,
)

import art_kit as aero
import qt_theme as theme
from branding import brand_icon
from cover_art import CoverLibrary, inspect_cover, store_cached_bytes
from hq_backend import API, FORMATS, URL
from hq_catalog import (
    APPROVAL, ARTIST_STATUSES, KINDS, NEW_ARTIST_OPTION, PRIORITY, REVIEW, STATUS,
    TASK_STATUS, artist_insert_payload, release_insert_payload, release_manifest,
    validate_artwork,
)
from hq_settings import load_settings, save_settings
from media_keys import MediaKeyListener
from notify import windows_toast
from qt_glass import apply_glass
from qt_visualizer import VisualizerWindow, pil_to_pixmap
from release_calendar import (
    distrokid_deadline, events_on_day, month_weeks, reminder_digest, shift_month,
    upcoming_reminders,
)
from stats_import import filter_rows, load_export_file, new_rows_only, summarise
from updater import BUILD_SHA, VERSION, compare_installers, latest_available_installer
from video_export import PRESETS, ExportJob, export_visualiser
from wav_analysis import MAX_PRIVATE_DOWNLOAD

PAGES = (
    "Dashboard", "Upload Centre", "Track Vault", "Artists", "Releases",
    "Applications", "Tasks", "Release Prep", "Artwork QA", "Stats",
)
HALL = "https://jayccreationzz.github.io/unbound-frequency/management.html"


class Bridge(QObject):
    finished = Signal(object)
    failed = Signal(str)
    progress = Signal(float, str)


def pil_icon():
    image = brand_icon().resize((64, 64))
    return QIcon(pil_to_pixmap(image))


class Chart(QWidget):
    def __init__(self, kind="line"):
        super().__init__()
        self.kind = kind
        self.points = []
        self.setMinimumHeight(160)

    def set_points(self, points):
        self.points = list(points or [])
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor(theme.CARD))
        if not self.points:
            painter.setPen(QColor(theme.DIM))
            painter.drawText(self.rect(), Qt.AlignCenter, "No stats in this range")
            return
        values = [float(p.get("earnings") or p.get("quantity") or 0) for p in self.points]
        peak = max(values) or 1
        w, h = self.width(), self.height()
        pad = 18
        if self.kind == "bars":
            bw = max(8, (w - pad * 2) / max(1, len(values)) - 6)
            for i, value in enumerate(values):
                bh = (h - pad * 2) * (value / peak)
                x = pad + i * ((w - pad * 2) / max(1, len(values)))
                painter.fillRect(int(x), int(h - pad - bh), int(bw), int(bh), QColor(theme.ACCENT))
        else:
            painter.setPen(QColor(theme.AERO))
            last = None
            for i, value in enumerate(values):
                x = pad + (w - pad * 2) * (i / max(1, len(values) - 1))
                y = h - pad - (h - pad * 2) * (value / peak)
                if last:
                    painter.drawLine(int(last[0]), int(last[1]), int(x), int(y))
                last = (x, y)
        painter.end()


class HQ(QMainWindow):
    def __init__(self):
        super().__init__()
        self.api = API()
        self.artists, self.releases, self.tracks = [], [], []
        self.applications, self.tasks, self.earnings = [], [], []
        self.covers = CoverLibrary()
        self.settings = load_settings()
        self.busy = False
        self.active_page = "Dashboard"
        self.batch_files = []
        self.viewer = None
        self.player_track = None
        self._volume = 75
        self._media = MediaKeyListener()
        self.setWindowTitle(f"Unbound Frequency HQ {VERSION}")
        self.resize(1360, 840)
        self.setMinimumSize(1040, 680)
        self.setWindowIcon(pil_icon())
        self.setStyleSheet(theme.STYLESHEET)
        self._build_login()
        QTimer.singleShot(0, lambda: apply_glass(self, acrylic=True))

    # ----- helpers -----
    def _btn(self, text, slot, kind="secondary"):
        btn = QPushButton(text)
        btn.setStyleSheet(theme.button_css(kind))
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(slot)
        return btn

    def _table(self, headers):
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.SingleSelection)
        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setStretchLastSection(True)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        return table

    def _fill(self, table, rows):
        table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, value in enumerate(row[1:]):
                table.setItem(r, c, QTableWidgetItem("" if value is None else str(value)))
        table.setProperty("ids", [row[0] for row in rows])

    def _selected_id(self, table):
        row = table.currentRow()
        ids = table.property("ids") or []
        if row < 0 or row >= len(ids):
            return None
        return ids[row]

    def run_job(self, work, done=None):
        if self.busy:
            self.status.setText("Finish the current operation first.")
            return False
        self.busy = True
        bridge = Bridge()
        if done:
            bridge.finished.connect(done)
        bridge.failed.connect(self._fail)
        bridge.finished.connect(lambda _r: self._idle())

        def runner():
            try:
                bridge.finished.emit(work())
            except Exception as exc:
                bridge.failed.emit(str(exc))
        threading.Thread(target=runner, daemon=True).start()
        self._bridge = bridge
        return True

    def _idle(self):
        self.busy = False

    def _fail(self, message):
        self.busy = False
        if hasattr(self, "status"):
            self.status.setText("Operation failed · " + message)
        QMessageBox.critical(self, "Unbound Frequency HQ", message)

    # ----- login -----
    def _build_login(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addStretch()
        card = QFrame()
        card.setStyleSheet(f"QFrame {{ background: {theme.CARD}; border-radius: 18px; }}")
        form = QVBoxLayout(card)
        title = QLabel("Unbound Frequency")
        title.setStyleSheet("font-size: 28px; font-weight: 700;")
        form.addWidget(title)
        form.addWidget(QLabel(f"HQ Studio {VERSION}  ·  Sign in to your control room"))
        self.email = QLineEdit()
        self.email.setPlaceholderText("Staff email")
        self.password = QLineEdit()
        self.password.setPlaceholderText("Password")
        self.password.setEchoMode(QLineEdit.Password)
        self.password.returnPressed.connect(self.sign_in)
        form.addWidget(self.email)
        form.addWidget(self.password)
        form.addWidget(self._btn("Sign in", self.sign_in, "primary"))
        form.addWidget(self._btn("Open web Management Hall", lambda: webbrowser.open(HALL), "ghost"))
        self.login_status = QLabel("Private label operations")
        form.addWidget(self.login_status)
        wrap = QHBoxLayout()
        wrap.addStretch()
        card.setFixedWidth(460)
        wrap.addWidget(card)
        wrap.addStretch()
        layout.addLayout(wrap)
        layout.addStretch()
        self.setCentralWidget(page)

    def sign_in(self):
        email, password = self.email.text().strip(), self.password.text()
        if not email or not password:
            QMessageBox.warning(self, "Sign in", "Enter your staff email and password.")
            return
        self.login_status.setText("Checking Supabase sign-in and staff role…")
        self.run_job(lambda: self.api.login(email, password), lambda _r: self.load_workspace())

    # ----- shell -----
    def load_workspace(self):
        root = QWidget()
        outer = QVBoxLayout(root)
        outer.setContentsMargins(10, 10, 10, 10)
        body = QHBoxLayout()
        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(214)
        self.sidebar.setStyleSheet(f"QFrame {{ background: rgba(21,24,38,210); border-radius: 16px; }}")
        side = QVBoxLayout(self.sidebar)
        brand = QLabel("Unbound\nFrequency HQ")
        brand.setStyleSheet("font-size: 16px; font-weight: 700; padding: 8px;")
        side.addWidget(brand)
        self.nav_buttons = {}
        for name in PAGES:
            btn = self._btn(name, lambda _=False, page=name: self.navigate(page), "ghost")
            btn.setStyleSheet(theme.button_css("ghost", align="left"))
            side.addWidget(btn)
            self.nav_buttons[name] = btn
        side.addStretch()
        side.addWidget(self._btn("WAV Studio", self.open_wav_visualizer, "ghost"))
        side.addWidget(self._btn("Check updates", self.check_for_updates, "ghost"))
        side.addWidget(self._btn("Sign out", self.sign_out, "ghost"))
        body.addWidget(self.sidebar)

        main = QVBoxLayout()
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Go to section   Ctrl+K")
        self.search.returnPressed.connect(self.open_quick_switch)
        top.addWidget(self.search, 1)
        self.status = QLabel(f"Secure connection · {self.api.role}")
        top.addWidget(self.status, 2)
        top.addWidget(self._btn("Sync library", self.refresh, "secondary"))
        main.addLayout(top)
        self.stack = QStackedWidget()
        self.pages = {}
        self._build_pages()
        self.vis_host = QWidget()
        self.vis_host_layout = QVBoxLayout(self.vis_host)
        self.vis_host_layout.setContentsMargins(0, 0, 0, 0)
        self.vis_host.hide()
        main.addWidget(self.vis_host)
        main.addWidget(self.stack, 1)
        body.addLayout(main, 1)
        outer.addLayout(body, 1)
        self.mini_host = QWidget()
        self.mini_layout = QVBoxLayout(self.mini_host)
        self.mini_layout.setContentsMargins(0, 0, 0, 0)
        self.mini_host.hide()
        outer.addWidget(self.mini_host)
        outer.addWidget(self._player_bar())
        self.setCentralWidget(root)
        self._build_menu()
        self._bind_keys()
        self._media.start(lambda action: QTimer.singleShot(0, lambda: self._media_action(action)))
        self.navigate("Dashboard")
        self.refresh()

    def _player_bar(self):
        bar = QFrame()
        bar.setFixedHeight(78)
        bar.setStyleSheet(f"QFrame {{ background: rgba(29,33,51,230); border-radius: 16px; }}")
        row = QHBoxLayout(bar)
        self.now_cover = QLabel()
        self.now_cover.setFixedSize(54, 54)
        row.addWidget(self.now_cover)
        text = QVBoxLayout()
        self.now_title = QLabel("Nothing playing")
        self.now_sub = QLabel("Press play to open a WAV")
        text.addWidget(self.now_title)
        text.addWidget(self.now_sub)
        row.addLayout(text, 1)
        row.addWidget(self._btn("Prev", lambda: self._skip(-1), "ghost"))
        self.play_btn = self._btn("Play", self._toggle, "primary")
        row.addWidget(self.play_btn)
        row.addWidget(self._btn("Next", lambda: self._skip(1), "ghost"))
        row.addWidget(self._btn("Stop", self._stop, "ghost"))
        self.seek = QSlider(Qt.Horizontal)
        self.seek.setRange(0, 1000)
        self.seek.sliderReleased.connect(self._seek_released)
        row.addWidget(self.seek, 2)
        self.clock = QLabel("0:00")
        row.addWidget(self.clock)
        vol = QSlider(Qt.Horizontal)
        vol.setRange(0, 100)
        vol.setValue(75)
        vol.setFixedWidth(90)
        vol.valueChanged.connect(self._set_volume)
        row.addWidget(vol)
        row.addWidget(self._btn("Expand", self._expand, "ghost"))
        self.player_timer = QTimer(self)
        self.player_timer.timeout.connect(self._player_tick)
        self.player_timer.start(250)
        return bar

    def _build_menu(self):
        menu = self.menuBar()
        file_menu = menu.addMenu("File")
        file_menu.addAction("Refresh catalogue", self.refresh)
        file_menu.addAction("Sign out", self.sign_out)
        view = menu.addMenu("View")
        for i, name in enumerate(PAGES, 1):
            view.addAction(name, lambda page=name: self.navigate(page))
        tools = menu.addMenu("Tools")
        tools.addAction("Add artist", self.add_artist)
        tools.addAction("Add album", self.add_album)
        tools.addAction("WAV visualiser", self.open_wav_visualizer)
        tools.addAction("Export visualiser video", self.open_export_dialog)
        tools.addAction("Detach visualiser", self.toggle_visualiser_dock)
        tools.addAction("Visualiser picture-in-picture", self.toggle_visualiser_pip)
        tools.addAction("Dock visualiser in main area", lambda: self._place_visualiser("window"))
        tools.addAction("Dock visualiser as side panel", lambda: self._place_visualiser("side"))
        tools.addAction("Mini visualiser above player", lambda: self._place_visualiser("mini"))
        tools.addAction("Import DistroKid stats", self.import_stats)
        tools.addAction("Check for HQ updates", self.check_for_updates)
        help_menu = menu.addMenu("Help")
        help_menu.addAction("About", lambda: QMessageBox.information(
            self, "About", f"Unbound Frequency HQ {VERSION}\nPrivate label operations."))

    def _bind_keys(self):
        QShortcut(QKeySequence("Ctrl+K"), self, self.open_quick_switch)
        for i, name in enumerate(PAGES[:9], 1):
            QShortcut(QKeySequence(f"Ctrl+{i}"), self, lambda page=name: self.navigate(page))
        QShortcut(QKeySequence("Space"), self, self._toggle)
        QShortcut(QKeySequence("Left"), self, lambda: self._skip(-1))
        QShortcut(QKeySequence("Right"), self, lambda: self._skip(1))
        QShortcut(QKeySequence("Ctrl+Shift+V"), self, self.toggle_visualiser_dock)
        QShortcut(QKeySequence("F8"), self, self.toggle_visualiser_dock)

    def navigate(self, page):
        if page not in self.pages:
            raise ValueError(f"Unknown HQ section: {page}")
        self.active_page = page
        widget = self.pages[page]
        self.stack.setCurrentWidget(widget)
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", widget)
        anim.setDuration(180)
        anim.setStartValue(0.15)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.finished.connect(lambda w=widget: w.setGraphicsEffect(None))
        anim.start()
        self._page_anim = anim
        for name, btn in self.nav_buttons.items():
            btn.setStyleSheet(theme.button_css("primary" if name == page else "ghost", align="left"))
        if page == "Dashboard":
            self._paint_dashboard()
        if page == "Stats":
            self._paint_stats()
        if page == "Releases":
            self._paint_calendar()

    def open_quick_switch(self):
        text = self.search.text().strip().lower() if hasattr(self, "search") else ""
        for name in PAGES:
            if text and text in name.lower():
                self.navigate(name)
                return
        self.navigate("Dashboard")

    # ----- pages -----
    def _page(self, name):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.pages[name] = page
        self.stack.addWidget(page)
        return page, layout

    def _build_pages(self):
        self._build_dashboard()
        self._build_upload()
        self._build_vault()
        self._build_artists()
        self._build_releases()
        self._build_simple_table("Applications", ["Artist", "Genre", "Stage", "Received"])
        self._build_tasks()
        self._build_prep()
        self._build_artwork()
        self._build_stats()

    def _build_dashboard(self):
        page, layout = self._page("Dashboard")
        self.dash_greet = QLabel("Dashboard")
        self.dash_greet.setStyleSheet("font-size: 26px; font-weight: 700;")
        layout.addWidget(self.dash_greet)
        hero = QHBoxLayout()
        self.hero_cover = QLabel()
        self.hero_cover.setFixedSize(148, 148)
        hero.addWidget(self.hero_cover)
        info = QVBoxLayout()
        self.hero_title = QLabel("Your catalogue starts here")
        self.hero_title.setStyleSheet("font-size: 24px; font-weight: 700;")
        self.hero_sub = QLabel("")
        info.addWidget(self.hero_title)
        info.addWidget(self.hero_sub)
        actions = QHBoxLayout()
        actions.addWidget(self._btn("Open", lambda: self.navigate("Releases"), "primary"))
        actions.addWidget(self._btn("Prepare release", lambda: self.navigate("Release Prep")))
        info.addLayout(actions)
        hero.addLayout(info, 1)
        layout.addLayout(hero)
        metrics = QHBoxLayout()
        self.metric_labels = {}
        for key in ("Artists", "Releases", "Private tracks", "Pending reviews"):
            box = QLabel(f"0\n{key}")
            box.setStyleSheet(f"background: {theme.CARD}; border-radius: 12px; padding: 12px; font-size: 16px;")
            metrics.addWidget(box)
            self.metric_labels[key] = box
        layout.addLayout(metrics)
        self.stats_card = QLabel("Artist stats · import a DistroKid export to see streams and earnings.")
        self.stats_card.setWordWrap(True)
        self.stats_card.setStyleSheet(f"background: {theme.CARD}; border-radius: 12px; padding: 12px;")
        layout.addWidget(self.stats_card)
        self.shelf = QHBoxLayout()
        layout.addLayout(self.shelf)
        row = QHBoxLayout()
        for label, page_name in (("Import recordings", "Upload Centre"), ("Review masters", "Track Vault"),
                                 ("Release planner", "Releases"), ("Stats", "Stats")):
            row.addWidget(self._btn(label, lambda _=False, p=page_name: self.navigate(p),
                                    "primary" if label.startswith("Import") else "secondary"))
        layout.addLayout(row)
        layout.addStretch()

    def _paint_dashboard(self):
        hour = datetime.datetime.now().hour
        greet = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
        self.dash_greet.setText(greet)
        featured = self.releases[0] if self.releases else None
        if featured:
            artist = next((a for a in self.artists if a["id"] == featured["artist_id"]), {})
            art = self.covers.resolve(featured, artist, featured.get("title"))
            self.hero_cover.setPixmap(pil_to_pixmap(aero.rounded(art, 148, 16)))
            self.hero_title.setText(featured.get("title") or "")
            self.hero_sub.setText(" · ".join(x for x in (
                artist.get("name"), featured.get("release_kind"), featured.get("status"),
                featured.get("planned_date") or "") if x))
        while self.shelf.count():
            item = self.shelf.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for release in self.releases[:6]:
            artist = next((a for a in self.artists if a["id"] == release["artist_id"]), {})
            art = self.covers.resolve(release, artist, release.get("title"))
            cell = QLabel()
            cell.setPixmap(pil_to_pixmap(aero.rounded(art, 92, 10)))
            cell.setToolTip(release.get("title"))
            self.shelf.addWidget(cell)
        self.shelf.addStretch()
        summary = summarise(self.earnings)
        if summary["rows"]:
            self.stats_card.setText(
                f"Artist stats · {summary['quantity']:,} units · ${summary['earnings']:.2f} · "
                f"{summary['rows']} DistroKid rows")
        else:
            self.stats_card.setText("Artist stats · import a DistroKid export to see streams and earnings.")

    def _build_upload(self):
        page, layout = self._page("Upload Centre")
        layout.addWidget(QLabel("Select artist, queue recordings, then save private drafts."))
        row = QHBoxLayout()
        self.artist_box = QComboBox()
        self.release_box = QComboBox()
        self.track_title = QLineEdit()
        self.track_title.setPlaceholderText("Custom title · one file only")
        self.artist_box.currentTextChanged.connect(self._update_release_choices)
        row.addWidget(self.artist_box)
        row.addWidget(self.release_box)
        row.addWidget(self.track_title)
        layout.addLayout(row)
        self.file_list = QListWidget()
        layout.addWidget(self.file_list, 1)
        self.upload_progress = QProgressBar()
        layout.addWidget(self.upload_progress)
        actions = QHBoxLayout()
        self.upload_button = self._btn("Upload private drafts", self.start_batch_upload, "primary")
        self.upload_button.setEnabled(False)
        actions.addWidget(self.upload_button)
        actions.addWidget(self._btn("Add audio files", self.choose_files))
        actions.addWidget(self._btn("Visualise WAV", self.visualize_queued_wav))
        actions.addWidget(self._btn("Clear queue", self.clear_upload_queue, "ghost"))
        layout.addLayout(actions)

    def choose_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Add audio masters", "",
                                                "Music masters (*.wav *.flac *.mp3 *.aiff *.aif *.m4a)")
        accepted = [p for p in paths if pathlib.Path(p).suffix.lower() in FORMATS]
        self.batch_files = list(dict.fromkeys(self.batch_files + accepted))
        self.file_list.clear()
        self.file_list.addItems([pathlib.Path(p).name for p in self.batch_files])
        self.upload_button.setEnabled(bool(self.batch_files))

    def clear_upload_queue(self):
        self.batch_files = []
        self.file_list.clear()
        self.upload_button.setEnabled(False)
        self.upload_progress.setValue(0)

    def start_batch_upload(self):
        if self.api.role not in ("owner", "editor"):
            QMessageBox.critical(self, "Permission denied", "Only Owner and Editor can upload private masters.")
            return
        artist = next((a for a in self.artists if a["name"] == self.artist_box.currentText()), None)
        if not artist or not self.batch_files:
            QMessageBox.warning(self, "Upload", "Choose an artist and add recordings first.")
            return
        release = next((r for r in self.releases if r["artist_id"] == artist["id"]
                        and r["title"] == self.release_box.currentText()), None)
        if QMessageBox.question(self, "Confirm private upload",
                                "Save these recordings as private drafts? Nothing is sent to DistroKid.") != QMessageBox.Yes:
            return
        tasks = list(self.batch_files)
        override = self.track_title.text().strip()

        def work():
            for path in tasks:
                title = override if len(tasks) == 1 and override else pathlib.Path(path).stem
                ext = pathlib.Path(path).suffix.lower()
                self.api.upload_master(path, artist["id"], release["id"] if release else None,
                                       title, FORMATS[ext])
            return len(tasks)

        def done(count):
            self.clear_upload_queue()
            self.status.setText(f"{count} private draft(s) uploaded — not published")
            self.refresh()
            self.navigate("Track Vault")
        self.run_job(work, done)

    def visualize_queued_wav(self):
        if not self.batch_files:
            return self.open_wav_visualizer()
        path = self.batch_files[0]
        if pathlib.Path(path).suffix.lower() != ".wav":
            QMessageBox.information(self, "WAV Visualiser", "Select a WAV recording.")
            return
        self._open_player(path)

    def _build_vault(self):
        page, layout = self._page("Track Vault")
        filt = QHBoxLayout()
        self.vault_query = QLineEdit()
        self.vault_query.setPlaceholderText("Search artist or title")
        self.vault_query.textChanged.connect(self.render_tracks)
        self.vault_status = QComboBox()
        self.vault_status.addItems(["All", *APPROVAL])
        self.vault_status.currentTextChanged.connect(self.render_tracks)
        filt.addWidget(self.vault_query, 1)
        filt.addWidget(self.vault_status)
        layout.addLayout(filt)
        self.vault_table = self._table(["Artist", "Title", "Release", "Approval", "Format"])
        self.vault_table.doubleClicked.connect(self.preview_selected)
        layout.addWidget(self.vault_table, 1)
        row = QHBoxLayout()
        row.addWidget(self._btn("WAV visualiser", self.visualize_private_wav, "primary"))
        row.addWidget(self._btn("Private preview", self.preview_selected))
        row.addWidget(self._btn("Review / approve", self.approve_selected))
        layout.addLayout(row)

    def render_tracks(self):
        if not hasattr(self, "vault_table"):
            return
        query = self.vault_query.text().lower()
        status = self.vault_status.currentText()
        artists = {a["id"]: a["name"] for a in self.artists}
        releases = {r["id"]: r["title"] for r in self.releases}
        rows = []
        for track in self.tracks:
            artist = artists.get(track["artist_id"], "Unknown")
            if query not in (artist + " " + track["title"]).lower():
                continue
            if status != "All" and status != track.get("approval"):
                continue
            rows.append((track["id"], artist, track["title"],
                         releases.get(track.get("release_id"), "Unassigned"),
                         track.get("approval"), str(track.get("mime_type") or "").split("/")[-1]))
        self._fill(self.vault_table, rows)

    def _selected_track(self):
        tid = self._selected_id(self.vault_table)
        return next((t for t in self.tracks if t["id"] == tid), None)

    def preview_selected(self):
        track = self._selected_track()
        if not track:
            return
        def done(url):
            link = url if str(url).startswith("http") else URL + "/storage/v1" + url
            webbrowser.open(link)
        self.run_job(lambda: self.api.sign_audio(track["storage_path"]), done)

    def approve_selected(self):
        track = self._selected_track()
        if not track:
            return
        if self.api.role not in ("owner", "editor"):
            QMessageBox.critical(self, "Not authorised", "Only owner/editor can review masters.")
            return
        self._edit_record("Track review — " + track["title"],
                          [("approval", "Approval", APPROVAL)], track,
                          lambda data: self.api.update("uf_master_tracks", track["id"], data))

    def visualize_private_wav(self):
        track = self._selected_track()
        if not track:
            QMessageBox.information(self, "Select a record", "Select a row first.")
            return
        if not str(track.get("original_filename") or "").lower().endswith(".wav"):
            QMessageBox.information(self, "WAV Visualiser", "The selected master is not a WAV.")
            return
        self._download_and_play(track)

    def _download_and_play(self, track):
        def work():
            folder = tempfile.TemporaryDirectory(prefix="uf_hq_listen_")
            signed = self.api.sign_audio(track["storage_path"])
            link = signed if str(signed).startswith("http") else URL + "/storage/v1" + signed
            dest = pathlib.Path(folder.name) / "private-preview.wav"
            total = 0
            with requests.get(link, stream=True, timeout=(15, 65)) as response:
                response.raise_for_status()
                with dest.open("wb") as output:
                    for part in response.iter_content(1024 * 1024):
                        total += len(part)
                        if total > MAX_PRIVATE_DOWNLOAD:
                            raise ValueError("WAV exceeds the private preview size limit.")
                        output.write(part)
            return str(dest), folder, track
        def done(result):
            path, folder, track = result
            self._temp_audio = folder
            self._open_player(path, track)
        self.run_job(work, done)

    def _build_artists(self):
        page, layout = self._page("Artists")
        self.artists_table = self._table(["Name", "Genre", "Status"])
        layout.addWidget(self.artists_table, 1)
        row = QHBoxLayout()
        row.addWidget(self._btn("Add artist", self.add_artist, "primary"))
        row.addWidget(self._btn("Add album for selected", self.add_album_for_selected))
        row.addWidget(self._btn("Edit selected", self.edit_artist))
        layout.addLayout(row)

    def add_artist(self, continue_to_album=False):
        if self.api.role not in ("owner", "editor"):
            QMessageBox.critical(self, "Not authorised", "This role cannot add artists.")
            return
        created = {}
        def save(data):
            payload = artist_insert_payload(data, self.artists)
            created["name"] = payload["name"]
            return self.api.insert("uf_managed_artists", payload)
        self._edit_record("Add artist", [
            ("name", "Artist name", None), ("slug", "Slug", None), ("genre", "Genre", None),
            ("status", "Status", ARTIST_STATUSES), ("public_profile_url", "Public profile URL", None),
            ("owner_notes", "Private notes", None),
        ], {"status": "development"}, save,
           after=(lambda: self.add_album(created.get("name"))) if continue_to_album else None)

    def add_album_for_selected(self):
        aid = self._selected_id(self.artists_table)
        artist = next((a for a in self.artists if a["id"] == aid), None)
        if artist:
            self.add_album(artist["name"])

    def edit_artist(self):
        aid = self._selected_id(self.artists_table)
        artist = next((a for a in self.artists if a["id"] == aid), None)
        if not artist:
            return
        if self.api.role not in ("owner", "editor"):
            QMessageBox.critical(self, "Not authorised", "This role cannot edit artists.")
            return
        self._edit_record("Artist — " + artist["name"], [
            ("genre", "Genre", None), ("status", "Status", ARTIST_STATUSES),
            ("owner_notes", "Private notes", None),
        ], artist, lambda data: self.api.update("uf_managed_artists", artist["id"], data))

    def _build_releases(self):
        page, layout = self._page("Releases")
        nav = QHBoxLayout()
        nav.addWidget(self._btn("Previous", lambda: self._shift_cal(-1), "ghost"))
        self.cal_title = QLabel("")
        nav.addWidget(self.cal_title)
        nav.addWidget(self._btn("Next", lambda: self._shift_cal(1), "ghost"))
        nav.addWidget(QLabel("DistroKid lead days"))
        self.lead_days = QSpinBox()
        self.lead_days.setRange(1, 90)
        self.lead_days.setValue(int(self.settings.get("distrokid_lead_days", 14)))
        nav.addWidget(self.lead_days)
        nav.addWidget(self._btn("Save lead time", self._save_lead))
        layout.addLayout(nav)
        self.calendar = QTableWidget(6, 7)
        self.calendar.setHorizontalHeaderLabels(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
        self.calendar.verticalHeader().setVisible(False)
        self.calendar.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.calendar.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.calendar)
        today = datetime.date.today()
        self._cal_year, self._cal_month = today.year, today.month
        self.releases_table = self._table(["Title", "Artist", "Stage", "Date"])
        layout.addWidget(self.releases_table, 1)
        row = QHBoxLayout()
        row.addWidget(self._btn("Add album", self.add_album, "primary"))
        row.addWidget(self._btn("Edit release", self.edit_release))
        row.addWidget(self._btn("Upload cover", self.upload_selected_cover))
        row.addWidget(self._btn("Open DistroKid", lambda: webbrowser.open("https://distrokid.com/mymusic/")))
        layout.addLayout(row)

    def _save_lead(self):
        self.settings = save_settings({"distrokid_lead_days": self.lead_days.value()})
        self._paint_calendar()

    def _shift_cal(self, delta):
        self._cal_year, self._cal_month = shift_month(self._cal_year, self._cal_month, delta)
        self._paint_calendar()

    def _paint_calendar(self):
        if not hasattr(self, "calendar"):
            return
        self.cal_title.setText(datetime.date(self._cal_year, self._cal_month, 1).strftime("%B %Y"))
        lead = self.lead_days.value()
        for r, week in enumerate(month_weeks(self._cal_year, self._cal_month)):
            for c, day in enumerate(week):
                events = events_on_day(self.releases, day, lead)
                text = str(day.day)
                for event in events[:2]:
                    mark = "●" if event["kind"] == "release" else "▸"
                    text += f"\n{mark} {event['release'].get('title')}"
                item = QTableWidgetItem(text)
                if day.month != self._cal_month:
                    item.setForeground(QColor(theme.DIM))
                self.calendar.setItem(r, c, item)
        self.calendar.resizeRowsToContents()

    def add_album(self, artist_name=None):
        if self.api.role not in ("owner", "editor"):
            QMessageBox.critical(self, "Not authorised", "This role cannot add albums.")
            return
        if not self.artists:
            if QMessageBox.question(self, "Add an artist first", "Add an artist now?") == QMessageBox.Yes:
                self.add_artist(continue_to_album=True)
            return
        names = [a["name"] for a in self.artists]
        defaults = {"release_kind": "album", "status": "planning", "artist": artist_name or names[0]}
        def save(data):
            return self.api.insert("uf_managed_releases",
                                   release_insert_payload(data, self.artists, self.releases))
        self._edit_record("Add album", [
            ("artist", "Artist", names), ("title", "Album / release title", None),
            ("release_kind", "Release type", KINDS), ("status", "Production stage", STATUS),
            ("planned_date", "Planned YYYY-MM-DD", None), ("distributor", "Distributor", None),
            ("distribution_url", "Streaming URL", None), ("private_notes", "Private notes", None),
        ], defaults, save)

    def edit_release(self):
        rid = self._selected_id(self.releases_table)
        release = next((r for r in self.releases if r["id"] == rid), None)
        if not release:
            return
        if self.api.role not in ("owner", "editor"):
            QMessageBox.critical(self, "Not authorised", "This role cannot edit releases.")
            return
        self._edit_record("Release — " + release["title"], [
            ("title", "Title", None), ("release_kind", "Release type", KINDS),
            ("status", "Production stage", STATUS), ("planned_date", "Planned YYYY-MM-DD", None),
            ("distributor", "Distributor", None), ("distribution_url", "Streaming URL", None),
            ("private_notes", "Private notes", None),
        ], release, lambda data: self.api.update("uf_managed_releases", release["id"], data))

    def _build_simple_table(self, name, headers):
        page, layout = self._page(name)
        table = self._table(headers)
        layout.addWidget(table, 1)
        setattr(self, name.lower() + "_table", table)
        if name == "Applications":
            layout.addWidget(self._btn("Review selected", self.review_application, "primary"))

    def review_application(self):
        aid = self._selected_id(self.applications_table)
        item = next((a for a in self.applications if a["id"] == aid), None)
        if item:
            self._edit_record("Applicant — " + item["artist_name"], [
                ("status", "Review stage", REVIEW), ("internal_notes", "Private notes", None),
            ], item, lambda data: self.api.update("uf_artist_applications", item["id"], data))

    def _build_tasks(self):
        page, layout = self._page("Tasks")
        self.tasks_table = self._table(["Title", "Priority", "Stage", "Due"])
        layout.addWidget(self.tasks_table, 1)
        row = QHBoxLayout()
        row.addWidget(self._btn("Add task", self.add_task, "primary"))
        row.addWidget(self._btn("Update task", self.edit_task))
        layout.addLayout(row)

    def add_task(self):
        self._edit_record("Create task", [
            ("title", "Task title", None), ("description", "Details", None),
            ("priority", "Priority", PRIORITY), ("status", "Stage", TASK_STATUS),
            ("due_date", "Due YYYY-MM-DD", None),
        ], {"priority": "normal", "status": "todo"},
           lambda data: self.api.insert("uf_management_tasks", data))

    def edit_task(self):
        tid = self._selected_id(self.tasks_table)
        item = next((t for t in self.tasks if t["id"] == tid), None)
        if item:
            self._edit_record("Task — " + item["title"], [
                ("title", "Task title", None), ("description", "Details", None),
                ("priority", "Priority", PRIORITY), ("status", "Stage", TASK_STATUS),
                ("due_date", "Due YYYY-MM-DD", None),
            ], item, lambda data: self.api.update("uf_management_tasks", item["id"], data))

    def _build_prep(self):
        page, layout = self._page("Release Prep")
        self.release_prep_box = QComboBox()
        layout.addWidget(self.release_prep_box)
        layout.addWidget(self._btn("Export release manifest", self.export_manifest, "primary"))
        layout.addWidget(self._btn("Open DistroKid My Music",
                                   lambda: webbrowser.open("https://distrokid.com/mymusic/")))
        layout.addWidget(QLabel("Preparation only. Nothing is submitted to DistroKid from HQ."))
        layout.addStretch()

    def export_manifest(self):
        index = self.release_prep_box.currentIndex()
        if index < 0 or index >= len(self.releases):
            return
        release = self.releases[index]
        artist = next((a for a in self.artists if a["id"] == release["artist_id"]), None)
        if not artist:
            return
        tracks = [t for t in self.tracks if t.get("release_id") == release["id"]]
        path, _ = QFileDialog.getSaveFileName(self, "Save manifest", "release-prep.json", "JSON (*.json)")
        if path:
            pathlib.Path(path).write_text(json.dumps(release_manifest(artist, release, tracks), indent=2),
                                          encoding="utf-8")

    def _build_artwork(self):
        page, layout = self._page("Artwork QA")
        row = QHBoxLayout()
        self.art_preview = QLabel()
        self.art_preview.setFixedSize(240, 240)
        row.addWidget(self.art_preview)
        side = QVBoxLayout()
        self.art_release_box = QComboBox()
        self.art_release_box.currentIndexChanged.connect(self.refresh_cover_preview)
        side.addWidget(self.art_release_box)
        side.addWidget(self._btn("Check album artwork", self.check_artwork, "primary"))
        side.addWidget(self._btn("Upload cover to release", self.upload_selected_cover))
        self.art_status = QLabel("Choose a cover JPG or PNG.")
        self.art_status.setWordWrap(True)
        side.addWidget(self.art_status)
        side.addStretch()
        row.addLayout(side, 1)
        layout.addLayout(row)
        layout.addStretch()

    def refresh_cover_preview(self):
        if not hasattr(self, "art_release_box"):
            return
        index = self.art_release_box.currentIndex()
        if index < 0 or index >= len(self.releases):
            return
        release = self.releases[index]
        artist = next((a for a in self.artists if a["id"] == release["artist_id"]), {})
        art = self.covers.resolve(release, artist, release.get("title"))
        self.art_preview.setPixmap(pil_to_pixmap(aero.rounded(art, 240, 16)))
        source = "uploaded cover" if release.get("cover_path") else "artist artwork fallback"
        self.art_status.setText(f"{release.get('title')}\nShowing {source}.")

    def check_artwork(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose artwork", "", "Images (*.png *.jpg *.jpeg)")
        if not path:
            return
        try:
            info = validate_artwork(path)
            self.art_status.setText(f"{info['width']} × {info['height']} · {info['message']}")
            self.art_preview.setPixmap(QPixmap(path).scaled(240, 240, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        except Exception as exc:
            QMessageBox.critical(self, "Artwork check failed", str(exc))

    def upload_selected_cover(self):
        release = None
        if self.active_page == "Artwork QA" and self.releases:
            index = self.art_release_box.currentIndex()
            if 0 <= index < len(self.releases):
                release = self.releases[index]
        if release is None:
            rid = self._selected_id(self.releases_table) if hasattr(self, "releases_table") else None
            release = next((r for r in self.releases if r["id"] == rid), None)
        if not release:
            QMessageBox.information(self, "Cover art", "Select a release first.")
            return
        if self.api.role not in ("owner", "editor"):
            QMessageBox.critical(self, "Not authorised", "Only Owner and Editor may upload cover art.")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Choose cover", "", "Images (*.png *.jpg *.jpeg)")
        if not path:
            return
        try:
            info = inspect_cover(path)
        except Exception as exc:
            QMessageBox.critical(self, "Cover art", str(exc))
            return
        if not info["approved_dimensions"]:
            if QMessageBox.question(self, "Cover dimensions", info["message"] + "\nUpload anyway?") != QMessageBox.Yes:
                return
        self.run_job(lambda: self.api.upload_cover(path, release["id"], release.get("cover_path")),
                     lambda _r: self.refresh())

    def _build_stats(self):
        page, layout = self._page("Stats")
        filt = QHBoxLayout()
        self.stats_artist = QComboBox()
        self.stats_artist.addItem("All artists")
        self.stats_artist.currentTextChanged.connect(self._paint_stats)
        self.stats_from = QLineEdit()
        self.stats_from.setPlaceholderText("From YYYY-MM")
        self.stats_to = QLineEdit()
        self.stats_to.setPlaceholderText("To YYYY-MM")
        filt.addWidget(self.stats_artist)
        filt.addWidget(self.stats_from)
        filt.addWidget(self.stats_to)
        filt.addWidget(self._btn("Apply", self._paint_stats))
        filt.addWidget(self._btn("Import DistroKid CSV/TSV", self.import_stats, "primary"))
        layout.addLayout(filt)
        self.stats_summary = QLabel("No earnings imported yet.")
        layout.addWidget(self.stats_summary)
        self.stats_chart = Chart("line")
        layout.addWidget(self.stats_chart)
        cols = QHBoxLayout()
        self.stats_stores = QLabel("")
        self.stats_tracks = QLabel("")
        self.stats_countries = QLabel("")
        for widget in (self.stats_stores, self.stats_tracks, self.stats_countries):
            widget.setWordWrap(True)
            widget.setStyleSheet(f"background: {theme.CARD}; border-radius: 12px; padding: 10px;")
            cols.addWidget(widget)
        layout.addLayout(cols)

    def _paint_stats(self):
        if not hasattr(self, "stats_chart"):
            return
        artist = self.stats_artist.currentText()
        rows = filter_rows(self.earnings, None if artist == "All artists" else artist,
                           start=self.stats_from.text().strip() or None,
                           end=self.stats_to.text().strip() or None)
        summary = summarise(rows)
        self.stats_summary.setText(
            f"{summary['rows']} rows · {summary['quantity']:,} units · ${summary['earnings']:.2f}")
        self.stats_chart.set_points(summary["months"])
        def block(title, items):
            lines = [title] + [f"{i['name']}: {i['quantity']:,} · ${i['earnings']:.2f}" for i in items]
            return "\n".join(lines) if items else title + "\n—"
        self.stats_stores.setText(block("Top stores", summary["stores"]))
        self.stats_tracks.setText(block("Top tracks", summary["tracks"]))
        self.stats_countries.setText(block("Countries", summary["countries"]))

    def import_stats(self):
        if self.api.role not in ("owner", "editor"):
            QMessageBox.critical(self, "Not authorised", "Only Owner and Editor may import earnings.")
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Import DistroKid earnings", "", "DistroKid export (*.csv *.tsv *.txt *.zip)")
        if not path:
            return
        def work():
            parsed = load_export_file(path)
            existing = {row.get("row_hash") for row in self.earnings}
            fresh, dupes = new_rows_only(parsed["rows"], existing)
            if fresh:
                self.api.insert_many("uf_distrokid_earnings", fresh)
            return len(fresh), dupes, parsed["skipped"]
        def done(result):
            added, dupes, skipped = result
            QMessageBox.information(self, "Stats import",
                                    f"Imported {added} new row(s).\nSkipped {dupes} duplicate(s) and {skipped} empty/repeated line(s).")
            self.refresh()
            self.navigate("Stats")
        self.run_job(work, done)

    # ----- data -----
    def refresh(self, finished=None):
        self.status.setText("Synchronising private label catalogue…")
        def load():
            artists = self.api.list("uf_managed_artists", "*", {"order": "name.asc"})
            releases = self.api.list("uf_managed_releases", "*", {"order": "title.asc"})
            tracks = self.api.list("uf_master_tracks", "*", {"order": "created_at.desc"})
            applications = self.api.list("uf_artist_applications", "*", {"order": "created_at.desc"})
            tasks = self.api.list("uf_management_tasks", "*", {"order": "created_at.desc"})
            try:
                earnings = self.api.list_all("uf_distrokid_earnings", "*", {"order": "sale_month.asc"})
            except Exception:
                earnings = []
            return artists, releases, tracks, applications, tasks, earnings
        def applied(result):
            self._apply_catalogue(result)
            self._sync_covers()
            self._maybe_remind()
            if finished:
                finished()
        if hasattr(self, "status"):
            self.run_job(load, applied)

    def _apply_catalogue(self, result):
        self.artists, self.releases, self.tracks, self.applications, self.tasks, self.earnings = result
        self.covers.hydrate_from_disk(self.releases)
        artists_by_id = {a["id"]: a["name"] for a in self.artists}
        self._fill(self.artists_table, [(a["id"], a["name"], a.get("genre"), a.get("status")) for a in self.artists])
        self._fill(self.releases_table, [(r["id"], r["title"], artists_by_id.get(r["artist_id"], ""),
                                          r.get("status"), r.get("planned_date") or "—") for r in self.releases])
        self._fill(self.applications_table, [(a["id"], a.get("artist_name"), a.get("genre"),
                                              a.get("status"), str(a.get("created_at") or "")[:10])
                                             for a in self.applications])
        self._fill(self.tasks_table, [(t["id"], t.get("title"), t.get("priority"), t.get("status"),
                                       t.get("due_date") or "—") for t in self.tasks])
        self.render_tracks()
        self.artist_box.clear()
        self.artist_box.addItems([a["name"] for a in self.artists])
        self._update_release_choices()
        self.release_prep_box.clear()
        self.release_prep_box.addItems([r["title"] + " · " + artists_by_id.get(r["artist_id"], "")
                                        for r in self.releases])
        self.art_release_box.blockSignals(True)
        self.art_release_box.clear()
        self.art_release_box.addItems([r["title"] + " · " + artists_by_id.get(r["artist_id"], "")
                                       for r in self.releases])
        self.art_release_box.blockSignals(False)
        self.stats_artist.blockSignals(True)
        current = self.stats_artist.currentText()
        self.stats_artist.clear()
        self.stats_artist.addItem("All artists")
        self.stats_artist.addItems(sorted({row.get("artist") for row in self.earnings if row.get("artist")}))
        if current:
            self.stats_artist.setCurrentText(current)
        self.stats_artist.blockSignals(False)
        counts = {
            "Artists": len(self.artists), "Releases": len(self.releases),
            "Private tracks": len(self.tracks),
            "Pending reviews": sum(t.get("approval") == "review" for t in self.tracks),
        }
        for key, label in self.metric_labels.items():
            label.setText(f"{counts[key]}\n{key}")
        self.status.setText(
            f"Connected · {len(self.artists)} artists · {len(self.releases)} releases · {len(self.tracks)} private masters")
        self._paint_dashboard()
        self._paint_calendar()
        self.refresh_cover_preview()
        self._paint_stats()

    def _update_release_choices(self):
        artist = next((a for a in self.artists if a["name"] == self.artist_box.currentText()), None)
        self.release_box.clear()
        self.release_box.addItem("Unassigned")
        if artist:
            self.release_box.addItems([r["title"] for r in self.releases if r["artist_id"] == artist["id"]])

    def _sync_covers(self):
        pending = [r for r in self.releases if r.get("cover_path")]
        if not pending or not self.api.token:
            return
        def work():
            loaded = []
            for release in pending:
                try:
                    signed = self.api.sign_cover(release["cover_path"])
                    link = signed if str(signed).startswith("http") else URL + "/storage/v1" + signed
                    response = requests.get(link, timeout=30)
                    response.raise_for_status()
                    image = store_cached_bytes(release["cover_path"], response.content)
                    if image is not None:
                        loaded.append((release["id"], image))
                except Exception:
                    continue
            return loaded
        def done(loaded):
            for rid, image in loaded:
                self.covers.remember(rid, image)
            self._paint_dashboard()
            self.refresh_cover_preview()
        threading.Thread(target=lambda: self._bridge_later(work, done), daemon=True).start()

    def _bridge_later(self, work, done):
        try:
            result = work()
        except Exception:
            return
        QTimer.singleShot(0, lambda: done(result))

    def _maybe_remind(self):
        today = datetime.date.today().isoformat()
        if self.settings.get("last_reminder_date") == today:
            return
        items = upcoming_reminders(
            self.releases,
            lead_days=self.settings.get("distrokid_lead_days", 14),
            horizon_days=self.settings.get("reminder_horizon_days", 10))
        digest = reminder_digest(items)
        if not digest:
            return
        self.settings = save_settings({"last_reminder_date": today})
        windows_toast("Unbound Frequency HQ", digest.split("\n")[0])
        QMessageBox.information(self, "Release calendar reminders", digest)

    # ----- editor -----
    def _edit_record(self, title, fields, record, writer, after=None):
        if self.api.role not in ("owner", "editor", "reviewer"):
            QMessageBox.critical(self, "Access", "Staff login required.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.resize(520, 420)
        form = QFormLayout(dialog)
        widgets = {}
        for key, label, options in fields:
            value = "" if record.get(key) is None else str(record.get(key))
            if options:
                widget = QComboBox()
                widget.addItems(list(options))
                if value:
                    widget.setCurrentText(value)
            elif key.endswith("notes") or key == "description":
                widget = QTextEdit(value)
                widget.setFixedHeight(70)
            else:
                widget = QLineEdit(value)
            form.addRow(label, widget)
            widgets[key] = widget
        buttons = QHBoxLayout()
        def save():
            data = {}
            for key, _label, options in fields:
                widget = widgets[key]
                data[key] = widget.currentText() if options else (
                    widget.toPlainText().strip() if isinstance(widget, QTextEdit) else widget.text().strip())
            dialog.accept()
            self.run_job(lambda: writer(data), lambda _r: self.refresh(after))
        buttons.addWidget(self._btn("Save changes", save, "primary"))
        buttons.addWidget(self._btn("Cancel", dialog.reject, "secondary"))
        form.addRow(buttons)
        dialog.exec()

    # ----- playback -----
    def open_wav_visualizer(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open WAV", "", "WAV (*.wav)")
        if path:
            self._open_player(path)

    def _open_player(self, path, track=None):
        if self.viewer is not None:
            self.viewer.close()
        artist = {}
        cover = None
        title = pathlib.Path(path).stem
        if track:
            artist = next((a for a in self.artists if a["id"] == track.get("artist_id")), {})
            release = next((r for r in self.releases if r["id"] == track.get("release_id")), None)
            cover = self.covers.resolve(release, artist, track.get("title"))
            title = track.get("title") or title
        self.viewer = VisualizerWindow(path, title, artist.get("name", "Local WAV"), cover, self)
        self.viewer.closed.connect(self._player_closed)
        self.viewer.dock_requested.connect(self.toggle_visualiser_dock)
        dock = self.settings.get("visualiser_dock") or "window"
        self._place_visualiser(dock)
        self.player_track = track
        self.now_title.setText(title)
        self.now_sub.setText(artist.get("name", "Local WAV"))
        if cover is not None:
            self.now_cover.setPixmap(pil_to_pixmap(aero.rounded(cover, 54, 8)))
        self.viewer.player.set_volume(self._volume / 100)

    def _place_visualiser(self, mode):
        if self.viewer is None:
            return
        self.settings = save_settings({"visualiser_dock": mode})
        self.vis_host.hide()
        self.mini_host.hide()
        if mode == "float":
            self.viewer.setParent(None)
            self.viewer.become_floating()
            return
        self.viewer.become_embedded()
        if mode == "mini":
            self.mini_layout.addWidget(self.viewer)
            self.viewer.setMaximumHeight(180)
            self.mini_host.show()
        elif mode == "side":
            self.vis_host_layout.addWidget(self.viewer)
            self.viewer.setMaximumHeight(16777215)
            self.vis_host.setMaximumHeight(280)
            self.vis_host.show()
        else:
            self.vis_host_layout.addWidget(self.viewer)
            self.viewer.setMaximumHeight(16777215)
            self.vis_host.setMaximumHeight(16777215)
            self.vis_host.show()
        self.viewer.show()

    def toggle_visualiser_dock(self):
        if self.viewer is None:
            self.open_wav_visualizer()
            return
        mode = "window" if self.viewer.floating else "float"
        self._place_visualiser(mode)

    def toggle_visualiser_pip(self):
        if self.viewer is None:
            return
        self.viewer.set_pip(not self.viewer.controls.isVisible() or not self.viewer.floating)
        if self.viewer.floating:
            self.settings = save_settings({"visualiser_dock": "float"})

    def _player_closed(self):
        self.viewer = None
        self.play_btn.setText("Play")
        folder = getattr(self, "_temp_audio", None)
        if folder:
            folder.cleanup()
            self._temp_audio = None

    def _toggle(self):
        if self.viewer is None:
            self.open_wav_visualizer()
            return
        self.viewer.toggle()
        self.play_btn.setText("Pause" if self.viewer.player.playing else "Play")

    def _stop(self):
        if self.viewer:
            self.viewer.stop()

    def _skip(self, step):
        wavs = [t for t in self.tracks if str(t.get("original_filename") or "").lower().endswith(".wav")]
        if not wavs:
            return
        current = self.player_track
        ids = [t["id"] for t in wavs]
        idx = (ids.index(current["id"]) + step) % len(wavs) if current and current["id"] in ids else 0
        self.navigate("Track Vault")
        self._download_and_play(wavs[idx])

    def _expand(self):
        if self.viewer:
            self.viewer.show()
            self.viewer.raise_()
        else:
            self.open_wav_visualizer()

    def _set_volume(self, value):
        self._volume = value
        if self.viewer:
            self.viewer.player.set_volume(value / 100)

    def _seek_released(self):
        if self.viewer:
            self.viewer.player.seek(self.seek.value() / 1000)

    def _player_tick(self):
        if not self.viewer:
            return
        player = self.viewer.player
        duration = player.analysis.duration or 1
        if not self.seek.isSliderDown():
            self.seek.setValue(int(1000 * player.elapsed / duration))
        self.clock.setText(f"{int(player.elapsed)//60}:{int(player.elapsed)%60:02d}")
        self.play_btn.setText("Pause" if player.playing else "Play")

    def _media_action(self, action):
        if action == "play_pause":
            self._toggle()
        elif action == "next":
            self._skip(1)
        elif action == "previous":
            self._skip(-1)
        elif action == "stop":
            self._stop()

    # ----- export / updates -----
    def open_export_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Export visualiser video")
        dialog.resize(520, 420)
        form = QFormLayout(dialog)
        wav = QLineEdit()
        browse = self._btn("Choose WAV", lambda: wav.setText(
            QFileDialog.getOpenFileName(dialog, "WAV", "", "WAV (*.wav)")[0] or wav.text()))
        form.addRow("WAV", wav)
        form.addRow("", browse)
        style = QComboBox(); style.addItems(["bars", "waveform", "radial", "particles"])
        preset = QComboBox()
        for key, info in PRESETS.items():
            preset.addItem(info["label"], key)
        start = QDoubleSpinBox(); start.setRange(0, 36000); start.setSuffix(" s")
        end = QDoubleSpinBox(); end.setRange(0, 36000); end.setSuffix(" s")
        title = QLineEdit(); artist = QLineEdit()
        overlay = QCheckBox("Cover art and title overlay"); overlay.setChecked(True)
        form.addRow("Style", style)
        form.addRow("Preset", preset)
        form.addRow("Start", start)
        form.addRow("End (0 = full track)", end)
        form.addRow("Title", title)
        form.addRow("Artist", artist)
        form.addRow(overlay)
        progress = QProgressBar()
        status = QLabel("Ready")
        form.addRow(progress)
        form.addRow(status)
        job = ExportJob()
        def start_export():
            if not wav.text():
                QMessageBox.warning(dialog, "Export", "Choose a WAV first.")
                return
            dest, _ = QFileDialog.getSaveFileName(dialog, "Save MP4", "visualiser.mp4", "MP4 (*.mp4)")
            if not dest:
                return
            cover = None
            if self.releases:
                release = self.releases[0]
                artist_row = next((a for a in self.artists if a["id"] == release["artist_id"]), {})
                cover = self.covers.resolve(release, artist_row, release.get("title"))
            bridge = Bridge()
            bridge.progress.connect(lambda p, m: (progress.setValue(int(p * 100)), status.setText(m)))
            bridge.failed.connect(lambda m: QMessageBox.critical(dialog, "Export", m))
            bridge.finished.connect(lambda path: status.setText("Saved " + str(path)))
            def work():
                return export_visualiser(
                    wav.text(), dest, style.currentText(), preset.currentData(),
                    start.value(), None if end.value() <= 0 else end.value(),
                    cover=cover, title=title.text(), artist=artist.text(),
                    overlay=overlay.isChecked(), job=job,
                    progress=lambda p, m: bridge.progress.emit(p, m))
            def runner():
                try:
                    bridge.finished.emit(work())
                except Exception as exc:
                    bridge.failed.emit(str(exc))
            threading.Thread(target=runner, daemon=True).start()
            dialog._bridge = bridge
        form.addRow(self._btn("Export MP4", start_export, "primary"))
        form.addRow(self._btn("Cancel export", job.request_cancel, "ghost"))
        dialog.exec()

    def check_for_updates(self):
        def done(build):
            state = compare_installers(BUILD_SHA, VERSION, build)
            if state == "unavailable":
                QMessageBox.information(self, "Updates", "No downloadable Windows build was found.")
                return
            if state == "current":
                QMessageBox.information(self, "Updates", f"You're on the latest build.\nVersion: {VERSION}")
                return
            if QMessageBox.question(self, "Updates", "A newer Windows HQ build is available. Open GitHub?") == QMessageBox.Yes:
                webbrowser.open(build["url"])
        self.run_job(latest_available_installer, done)

    def sign_out(self):
        self._media.stop()
        if self.viewer:
            self.viewer.close()
        self.api = API()
        self.artists, self.releases, self.tracks = [], [], []
        self.applications, self.tasks, self.earnings = [], [], []
        self.covers.clear()
        self._build_login()

    def closeEvent(self, event):
        self._media.stop()
        if self.viewer:
            self.viewer.close()
        super().closeEvent(event)


def run():
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Unbound Frequency HQ")
    window = HQ()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(run())
