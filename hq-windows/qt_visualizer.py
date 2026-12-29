"""Qt WAV visualiser window with full-screen styles and export entry point."""
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QCheckBox, QSlider,
)

import qt_theme as theme
from wav_player import WavPlayer
from wav_visualizer import STYLES, render_visual_style


def pil_to_pixmap(image):
    rgb = image.convert("RGB")
    data = rgb.tobytes("raw", "RGB")
    qimg = QImage(data, rgb.width, rgb.height, rgb.width * 3, QImage.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


class VisualizerWindow(QWidget):
    closed = Signal()

    def __init__(self, path, title="", artist="", cover=None, parent=None):
        super().__init__(parent)
        self.player = WavPlayer(path)
        self.title_text = title or path
        self.artist_text = artist or "Local WAV"
        self.cover = cover
        self.style = "bars"
        self.hide_chrome = False
        self.setWindowTitle("WAV Visualiser · Unbound Frequency HQ")
        self.resize(1100, 740)
        self.setStyleSheet(theme.STYLESHEET + f"QWidget {{ background: {theme.BASE}; }}")
        layout = QVBoxLayout(self)
        self.stage = QLabel()
        self.stage.setAlignment(Qt.AlignCenter)
        self.stage.setMinimumHeight(360)
        layout.addWidget(self.stage, 1)
        self.controls = QWidget()
        row = QHBoxLayout(self.controls)
        self.play_btn = QPushButton("Play")
        self.play_btn.setStyleSheet(theme.button_css("primary"))
        self.play_btn.clicked.connect(self.toggle)
        row.addWidget(self.play_btn)
        for label, slot in (("Stop", self.stop), ("Full screen", self.toggle_fullscreen)):
            btn = QPushButton(label)
            btn.setStyleSheet(theme.button_css("secondary"))
            btn.clicked.connect(slot)
            row.addWidget(btn)
        self.style_box = QComboBox()
        self.style_box.addItems(STYLES)
        self.style_box.currentTextChanged.connect(self.set_style)
        row.addWidget(self.style_box)
        self.chrome = QCheckBox("Hide chrome")
        self.chrome.toggled.connect(self._chrome)
        row.addWidget(self.chrome)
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
        self.timer.start(40)

    def set_style(self, style):
        if style in STYLES:
            self.style = style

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
        if self.isFullScreen():
            self.exit_fullscreen()
        else:
            self.showFullScreen()
            self._apply_chrome()

    def exit_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            self.controls.show()

    def _chrome(self, hidden):
        self.hide_chrome = bool(hidden)
        self._apply_chrome()

    def _apply_chrome(self):
        self.controls.setVisible(not (self.isFullScreen() and self.hide_chrome))

    def _tick(self):
        elapsed, bars = self.player.tick()
        w = max(320, self.stage.width())
        h = max(180, self.stage.height())
        frame = render_visual_style(
            self.style, w, h, bars, self.player.analysis.overview, elapsed,
            self.player.analysis.duration,
            now=(self.title_text, self.artist_text, self.cover))
        self.stage.setPixmap(pil_to_pixmap(frame))
        self.clock.setText(f"{int(elapsed)//60:02d}:{int(elapsed)%60:02d}")
        if not self.player.playing and self.play_btn.text() == "Pause":
            self.play_btn.setText("Play")

    def closeEvent(self, event):
        self.timer.stop()
        self.player.close()
        self.closed.emit()
        super().closeEvent(event)
