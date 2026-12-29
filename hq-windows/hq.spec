# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Unbound Frequency HQ 3.1.
# Qt Widgets/Gui/Core/OpenGL only. Unused Qt DLLs are stripped after Analysis
# because PySide hooks can still collect them when excludes miss plugin deps.

from PyInstaller.utils.hooks import collect_submodules, collect_all

soundfile_datas, soundfile_binaries, soundfile_hidden = collect_all("soundfile")
ffmpeg_datas, ffmpeg_binaries, ffmpeg_hidden = collect_all("imageio_ffmpeg")

DROP = (
    "qt6pdf", "qt6qml", "qt6quick", "qt6virtualkeyboard", "qt6webengine",
    "qt6charts", "qt6multimedia", "qt63d", "qt6designer", "qt6shadertools",
    "pdf", "qml", "quick", "virtualkeyboard",
)


def _keep(entry):
    name = str(entry[0]).replace("\\", "/").lower()
    return not any(token in name for token in DROP)


a = Analysis(
    ["unbound_hq.py"],
    pathex=[],
    binaries=soundfile_binaries + ffmpeg_binaries,
    datas=[("artwork", "artwork")] + soundfile_datas + ffmpeg_datas,
    hiddenimports=collect_submodules("tusclient") + collect_submodules("pygame")
    + soundfile_hidden + ffmpeg_hidden + ["PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter", "_tkinter", "aero", "aero_shell", "hq_features", "wav_visualizer",
        "PySide6.QtWebEngine", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
        "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.QtBluetooth", "PySide6.QtNfc",
        "PySide6.QtPositioning", "PySide6.QtLocation", "PySide6.QtSensors",
        "PySide6.QtSerialPort", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
        "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.QtQml",
        "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtMultimedia",
        "PySide6.QtMultimediaWidgets", "PySide6.QtNetworkAuth", "PySide6.QtRemoteObjects",
        "PySide6.QtScxml", "PySide6.QtStateMachine", "PySide6.QtTextToSpeech",
        "PySide6.QtWebSockets", "PySide6.QtWebChannel", "PySide6.QtDesigner",
        "PySide6.QtHelp", "PySide6.QtTest", "PySide6.QtSql",
    ],
    noarchive=False,
)
a.binaries = [item for item in a.binaries if _keep(item)]
a.datas = [item for item in a.datas if _keep(item)]
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="Unbound-Frequency-HQ",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon="uf-hq.ico",
)
