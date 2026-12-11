# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for 1 CLICK VIDEO Studio (.exe).

Bundles:
- bin/ (ffmpeg.exe, ffprobe.exe, node.exe)
- engines/stickman-video-director/ (Engine B6 + 774 SFX & BGM)
Excludes:
- app/data/ (project data, SQLite DB, logs, exports remain external & excluded from handoff ZIP)

NOTE: Only run `pyinstaller packaging/1ClickVideoStudio.spec` when explicitly requested by the user.
"""

from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent

datas = [
    (str(ROOT / "bin"), "bin"),
    (str(ROOT / "engines" / "stickman-video-director"), "engines/stickman-video-director"),
]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "PySide6.QtCore",
        "PySide6.QtGui",
        "PySide6.QtWidgets",
        "google.genai",
        "openai",
        "edge_tts",
        "yt_dlp",
        "PIL",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["app.data"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="1ClickVideoStudio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # Standalone GUI window, no console/.bat needed
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="1ClickVideoStudio",
)
