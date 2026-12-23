# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
import os
from PyInstaller.utils.hooks import collect_all, collect_submodules

project_dir = Path(SPECPATH).resolve()

# Vosk (wake word)
vosk_data, vosk_bin, vosk_hidden = collect_all("vosk")
import vosk as _vosk_pkg
_vosk_dir = os.path.dirname(_vosk_pkg.__file__)

# sherpa-onnx (Piper TTS)
sherpa_data, sherpa_bin, sherpa_hidden = collect_all("sherpa_onnx")

# uvicorn
uvicorn_hidden = collect_submodules("uvicorn")

# Свои данные: frontend + models
datas = [
    (str(project_dir / "frontend"), "frontend"),
]
models_dir = project_dir / "models"
if models_dir.exists():
    datas.append((str(models_dir), "models"))

# Свои модули
own_hidden = [
    "backend",
    "backend.main",
    "backend.commands",
    "backend.config",
    "backend.nlu",
    "backend.openai_client",
    "backend.wake_word",
    "backend.tts",
    "updater",
]

# Иконка
icon_path = project_dir / "icon.ico"
icon_arg = str(icon_path) if icon_path.exists() else None

a = Analysis(
    ["launcher.py"],
    pathex=[str(project_dir)],
    binaries=vosk_bin + sherpa_bin,
    datas=(
        vosk_data
        + sherpa_data
        + datas
        + [(_vosk_dir, "vosk")]
    ),
    hiddenimports=(
        vosk_hidden
        + sherpa_hidden
        + uvicorn_hidden
        + own_hidden
    ),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "matplotlib",
        "pandas",
        "PIL",
        "PyQt5",
        "PyQt6",
        "PySide2",
        "PySide6",
        "openwakeword",
        "edge_tts",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="VoiceAssistant",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon=icon_arg,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="VoiceAssistant",
)