# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec для VoiceAssistant (onedir).
Сборка: pyinstaller launcher.spec
Результат: dist/VoiceAssistant/VoiceAssistant.exe
"""
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules

project_dir = Path(SPECPATH).resolve()

# --- Пакеты с нативными библиотеками и данными ---
oww_data, oww_bin, oww_hidden = collect_all("openwakeword")
onnx_data, onnx_bin, onnx_hidden = collect_all("onnxruntime")
sd_data, sd_bin, sd_hidden = collect_all("sounddevice")
webview_data, webview_bin, webview_hidden = collect_all("webview")
pythonnet_data, pythonnet_bin, pythonnet_hidden = collect_all("pythonnet")

# --- scipy нужен openWakeWord (scipy.sparse и др.) ---
scipy_data, scipy_bin, scipy_hidden = collect_all("scipy")

# --- Динамические импорты uvicorn ---
uvicorn_hidden = collect_submodules("uvicorn")

# --- Собственные данные проекта ---
datas = [
    (str(project_dir / "frontend"), "frontend"),
]
models_dir = project_dir / "models"
if models_dir.exists():
    datas.append((str(models_dir), "models"))

# --- Наши модули ---
own_hidden = [
    "backend",
    "backend.main",
    "backend.commands",
    "backend.config",
    "backend.openai_client",
    "backend.wake_word",
    "backend.tts",
    "updater",
]

a = Analysis(
    ["launcher.py"],
    pathex=[str(project_dir)],
    binaries=(
        oww_bin
        + onnx_bin
        + sd_bin
        + webview_bin
        + pythonnet_bin
        + scipy_bin
    ),
    datas=(
        oww_data
        + onnx_data
        + sd_data
        + webview_data
        + pythonnet_data
        + scipy_data
        + datas
    ),
    hiddenimports=(
        oww_hidden
        + onnx_hidden
        + sd_hidden
        + webview_hidden
        + pythonnet_hidden
        + uvicorn_hidden
        + own_hidden
        + scipy_hidden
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
    console=True,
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