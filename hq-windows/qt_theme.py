"""Aero / Apple Music palette and Qt stylesheet for HQ 3.0."""

BASE = "#0b0d16"
SURFACE = "#151826"
CARD = "#1d2133"
FIELD = "#10131f"
LINE = "#323a55"
TEXT = "#f5f7ff"
DIM = "#aab3cc"
ACCENT = "#ff3d6e"
ACCENT_SOFT = "#ff8fab"
AERO = "#4cc9ff"
GOOD = "#7ee0b0"

STYLESHEET = f"""
QWidget {{ background: transparent; color: {TEXT}; font-family: "Segoe UI", "Noto Sans", sans-serif; font-size: 13px; }}
QMainWindow, QDialog {{ background: {BASE}; }}
QLineEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
  background: {FIELD}; color: {TEXT}; border: 1px solid {LINE}; border-radius: 8px; padding: 7px 10px;
  selection-background-color: #5a2340;
}}
QComboBox QAbstractItemView {{ background: {CARD}; color: {TEXT}; selection-background-color: #5a2340; }}
QTableWidget {{
  background: {CARD}; color: {TEXT}; gridline-color: {LINE}; border: 1px solid {LINE}; border-radius: 10px;
  alternate-background-color: #191d2d;
}}
QHeaderView::section {{ background: #252a40; color: {DIM}; padding: 8px; border: 0; }}
QTableWidget::item:selected {{ background: #5a2340; }}
QScrollBar:vertical {{ background: {CARD}; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #3a4160; border-radius: 5px; min-height: 24px; }}
QScrollBar:horizontal {{ background: {CARD}; height: 10px; }}
QScrollBar::handle:horizontal {{ background: #3a4160; border-radius: 5px; min-width: 24px; }}
QProgressBar {{ background: {CARD}; border: 0; border-radius: 4px; height: 8px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 4px; }}
QSlider::groove:horizontal {{ height: 4px; background: #2c3350; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 14px; margin: -6px 0; background: white; border-radius: 7px; }}
QToolTip {{ background: {CARD}; color: {TEXT}; border: 1px solid {LINE}; }}
"""


def button_css(kind="primary", align="center"):
    align_rule = f" text-align: {align};" if align != "center" else ""
    if kind == "primary":
        return (f"QPushButton {{ background: {ACCENT}; color: white; border: 0; border-radius: 16px;"
                f" padding: 8px 16px; font-weight: 600;{align_rule} }}"
                "QPushButton:hover { background: #ff6f93; }"
                "QPushButton:disabled { background: #3a3140; color: #8b8494; }")
    if kind == "ghost":
        return (f"QPushButton {{ background: #1b1f31; color: {DIM}; border: 0; border-radius: 16px;"
                f" padding: 8px 14px;{align_rule} }}"
                "QPushButton:hover { background: #262b40; color: white; }")
    return ("QPushButton { background: #2a3148; color: #f2f5ff; border: 0; border-radius: 16px;"
            " padding: 8px 14px; }"
            "QPushButton:hover { background: #3a4260; }")
