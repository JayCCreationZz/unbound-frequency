"""Detachable Qt visualiser with GPU present and a QPainter fallback."""
from PySide6.QtCore import Qt, QTimer, Signal, QPoint, QRect
from PySide6.QtGui import QImage, QPixmap, QKeySequence, QShortcut, QPainter, QGuiApplication
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QCheckBox, QSlider, QDoubleSpinBox,
)

import qt_theme as theme
from hq_settings import load_settings, save_settings
from vis_engine import PRESETS, STYLES, VisState, render_frame
from wav_player import WavPlayer

try:
    from PySide6.QtOpenGLWidgets import QOpenGLWidget
except Exception:  # pragma: no cover - optional GL bindings
    QOpenGLWidget = None


def pil_to_pixmap(image):
    rgb = image.convert("RGB")
    data = rgb.tobytes("raw", "RGB")
    qimg = QImage(data, rgb.width, rgb.height, rgb.width * 3, QImage.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


class VisSurface(QWidget):
    """Paints the latest frame. Uses OpenGL when a context can be created."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.frame = None
        self.gl = None
        self.setMinimumSize(240, 140)
        if QOpenGLWidget is not None and QGuiApplication.platformName() != "offscreen":
            try:
                self.gl = QOpenGLWidget(self)
                layout = QVBoxLayout(self)
                layout.setContentsMargins(0, 0, 0, 0)
                layout.addWidget(self.gl)
                self.gl.paintGL = self._paint_gl
            except Exception:
                self.gl = None

    def set_frame(self, image):
        self.frame = image
        if self.gl is not None:
            self.gl.update()
        else:
            self.update()

    def _paint_gl(self):
        if self.frame is None or self.gl is None:
            return
        painter = QPainter(self.gl)
        painter.drawImage(self.gl.rect(), self.frame)
        painter.end()

    def paintEvent(self, _event):
        if self.gl is not None or self.frame is None:
            return
        painter = QPainter(self)
        painter.drawImage(self.rect(), self.frame)
        painter.end()

    def resizeEvent(self, event):
        if self.gl is not None:
            self.gl.setGeometry(self.rect())
        super().resizeEvent(event)


class VisualizerWindow(QWidget):
    closed = Signal()
    dock_requested = Signal()

    def __init__(self, path, title="", artist="", cover=None, parent=None, floating=False):
        super().__init__(parent)
        self.player = WavPlayer(path)
        self.title_text = title or path
        self.artist_text = artist or "Local WAV"
        self.cover = cover
        self.state = VisState()
        self.floating = floating
        settings = load_settings()
        self.style = settings.get("visualiser_style") if settings.get("visualiser_style") in STYLES else "bars"
        preset = settings.get("visualiser_preset") or "studio"
        self.vis_settings = dict(PRESETS.get(preset, PRESETS["studio"]))
        self.vis_settings.update(settings.get("visualiser_settings") or {})
        self.hide_chrome = bool(settings.get("hide_visualiser_chrome"))
        self.setWindowTitle("WAV Visualiser · Unbound Frequency HQ")
        self.resize(1100, 740)
        self.setStyleSheet(theme.STYLESHEET + f"QWidget {{ background: {theme.BASE}; }}")
        self._drag = None
        layout = QVBoxLayout(self)
        self.stage = VisSurface(self)
        layout.addWidget(self.stage, 1)
        self.controls = QWidget()
        row = QHBoxLayout(self.controls)
        self.play_btn = QPushButton("Play")
        self.play_btn.setStyleSheet(theme.button_css("primary"))
        self.play_btn.clicked.connect(self.toggle)
        row.addWidget(self.play_btn)
        for label, slot in (("Stop", self.stop), ("Full screen", self.toggle_fullscreen),
                            ("Detach", self._request_dock)):
            btn = QPushButton(label)
            btn.setStyleSheet(theme.button_css("secondary"))
            btn.clicked.connect(slot)
            row.addWidget(btn)
            if label == "Detach":
                self.dock_btn = btn
        self.style_box = QComboBox()
        self.style_box.addItems(STYLES)
        self.style_box.setCurrentText(self.style)
        self.style_box.currentTextChanged.connect(self.set_style)
        row.addWidget(self.style_box)
        self.preset_box = QComboBox()
        self.preset_box.addItems(list(PRESETS))
        self.preset_box.setCurrentText(preset if preset in PRESETS else "studio")
        self.preset_box.currentTextChanged.connect(self.apply_preset)
        row.addWidget(self.preset_box)
        self.sensitivity = QDoubleSpinBox()
        self.sensitivity.setRange(0.4, 2.0)
        self.sensitivity.setSingleStep(0.05)
        self.sensitivity.setValue(float(self.vis_settings.get("sensitivity", 1.0)))
        self.sensitivity.valueChanged.connect(self._store_settings)
        row.addWidget(self.sensitivity)
        self.chrome = QCheckBox("Hide chrome")
        self.chrome.setChecked(self.hide_chrome)
        self.chrome.toggled.connect(self._chrome)
        row.addWidget(self.chrome)
        self.on_top = QCheckBox("On top")
        self.on_top.setChecked(bool(settings.get("visualiser_on_top", True)))
        self.on_top.toggled.connect(self.set_always_on_top)
        row.addWidget(self.on_top)
        self.opacity = QSlider(Qt.Horizontal)
        self.opacity.setRange(35, 100)
        self.opacity.setValue(int(float(settings.get("visualiser_opacity", 1.0)) * 100))
        self.opacity.setFixedWidth(70)
        self.opacity.valueChanged.connect(self._set_opacity)
        row.addWidget(self.opacity)
        self.volume = QSlider(Qt.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(75)
        self.volume.valueChanged.connect(lambda v: self.player.set_volume(v / 100))
        row.addWidget(self.volume, 1)
        self.clock = QLabel("00:00")
        row.addWidget(self.clock)
        layout.addWidget(self.controls)
        QShortcut(QKeySequence("F11"), self, self.toggle_fullscreen)
        QShortcut(QKeySequence("Esc"), self, self.exit_fullscreen)
        QShortcut(QKeySequence("Space"), self, self.toggle)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)
        if floating:
            self.become_floating()

    def set_style(self, style):
        if style in STYLES:
            self.style = style
            save_settings({"visualiser_style": style})

    def apply_preset(self, name):
        if name not in PRESETS:
            return
        self.vis_settings = dict(PRESETS[name])
        self.sensitivity.setValue(self.vis_settings["sensitivity"])
        self._store_settings()
        save_settings({"visualiser_preset": name})

    def _store_settings(self):
        self.vis_settings["sensitivity"] = float(self.sensitivity.value())
        save_settings({"visualiser_settings": self.vis_settings})

    def toggle(self):
        try:
            self.player.play()
        except Exception as exc:
            self.clock.setText(str(exc))
            return
        self.play_btn.setText("Pause" if self.player.playing else "Play")

    def stop(self):
        self.player.stop()
        self.play_btn.setText("Play")

    def toggle_fullscreen(self):
        screen = self.screen() or QGuiApplication.primaryScreen()
        if self.isFullScreen():
            self.exit_fullscreen()
        else:
            if screen is not None:
                self.setGeometry(screen.geometry())
            self.showFullScreen()
            self._apply_chrome()

    def exit_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            self.controls.show()

    def _chrome(self, hidden):
        self.hide_chrome = bool(hidden)
        save_settings({"hide_visualiser_chrome": self.hide_chrome})
        self._apply_chrome()

    def _apply_chrome(self):
        self.controls.setVisible(not (self.isFullScreen() and self.hide_chrome))

    def _request_dock(self):
        self.dock_requested.emit()

    def become_floating(self):
        self.floating = True
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.dock_btn.setText("Dock")
        settings = load_settings()
        geo = settings.get("visualiser_geometry")
        if isinstance(geo, list) and len(geo) == 4:
            self.setGeometry(*[int(v) for v in geo])
        self.setWindowOpacity(float(settings.get("visualiser_opacity", 1.0)))
        self.show()

    def become_embedded(self):
        self.floating = False
        self.setWindowFlags(Qt.Widget)
        self.dock_btn.setText("Detach")
        self.setWindowOpacity(1.0)

    def _set_opacity(self, value):
        opacity = max(0.35, min(1.0, value / 100))
        if self.floating:
            self.setWindowOpacity(opacity)
        save_settings({"visualiser_opacity": opacity})

    def set_always_on_top(self, enabled):
        if not self.floating:
            return
        flags = self.windowFlags()
        if enabled:
            flags |= Qt.WindowStaysOnTopHint
        else:
            flags &= ~Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.show()
        save_settings({"visualiser_on_top": bool(enabled)})

    def set_pip(self, enabled):
        if enabled:
            self.become_floating()
            self.resize(360, 220)
            self.controls.hide()
        else:
            self.controls.show()
            self.resize(720, 460)
        save_settings({"visualiser_pip": bool(enabled)})

    def mousePressEvent(self, event):
        if self.floating and event.button() == Qt.LeftButton:
            self._drag = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.floating and self._drag is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.floating:
            self._snap()
            self._remember()
        self._drag = None
        super().mouseReleaseEvent(event)

    def _snap(self):
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        geo = self.frameGeometry()
        margin = 18
        x, y = geo.x(), geo.y()
        if abs(geo.left() - area.left()) < margin:
            x = area.left()
        if abs(geo.right() - area.right()) < margin:
            x = area.right() - geo.width()
        if abs(geo.top() - area.top()) < margin:
            y = area.top()
        if abs(geo.bottom() - area.bottom()) < margin:
            y = area.bottom() - geo.height()
        self.move(x, y)

    def _remember(self):
        geo = self.geometry()
        save_settings({"visualiser_geometry": [geo.x(), geo.y(), geo.width(), geo.height()]})

    def _tick(self):
        elapsed, bars = self.player.tick()
        w = max(240, self.stage.width())
        h = max(140, self.stage.height())
        frame = render_frame(
            w, h, bars, self.player.peaks, self.player.samples, self.player.analysis.overview,
            elapsed, self.player.analysis.duration, self.cover, self.style,
            self.vis_settings, self.player.beat, self.state)
        self.stage.set_frame(frame)
        self.clock.setText(f"{int(elapsed)//60:02d}:{int(elapsed)%60:02d}")
        if not self.player.playing and self.play_btn.text() == "Pause":
            self.play_btn.setText("Play")

    def closeEvent(self, event):
        self.timer.stop()
        if self.floating:
            self._remember()
        self.player.close()
        self.closed.emit()
        super().closeEvent(event)
