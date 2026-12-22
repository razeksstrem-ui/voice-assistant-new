"""
Простой апдейтер через GitHub Releases.
Работает только в собранном .exe (is_frozen()).
"""
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

APP_NAME = "VoiceAssistant"
APP_VERSION = "1.0.0"
GITHUB_REPO = "razeksstrem-ui/voice-assistant-new"   # ЗАМЕНИТЕ на свой репозиторий


def check_for_updates() -> bool:
    """
    Возвращает True, если обновление скачано и запущен внешний апдейтер
    (текущий процесс должен завершиться). False — если обновления нет
    или что-то пошло не так.
    """
    if "your-username" in GITHUB_REPO:
        print("[update] GITHUB_REPO не настроен — пропускаем проверку.")
        return False

    # 1. Узнаём последний релиз
    try:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
        req = urllib.request.Request(url, headers={"User-Agent": APP_NAME})
        with urllib.request.urlopen(req, timeout=10) as r:
            release = json.loads(r.read().decode())
    except Exception as e:
        print(f"[update] Не удалось проверить обновления: {e}")
        return False

    latest = release.get("tag_name", "").lstrip("v")
    if not latest:
        print("[update] Не удалось определить версию релиза.")
        return False
    if latest == APP_VERSION:
        print(f"[update] Версия актуальна ({APP_VERSION}).")
        return False

    # 2. Ищем zip-ассет
    asset_url = None
    for asset in release.get("assets", []):
        if asset["name"].lower().endswith(".zip"):
            asset_url = asset["browser_download_url"]
            break
    if not asset_url:
        print("[update] В релизе нет zip-архива.")
        return False

    print(f"[update] Доступна версия {latest}, скачиваю...")

    # 3. Скачиваем и распаковываем во временную папку
    try:
        app_dir = Path(sys.executable).parent
        staging = Path(tempfile.gettempdir()) / f"{APP_NAME}-update"
        if staging.exists():
            shutil.rmtree(staging)
        staging.mkdir(parents=True)

        zip_path = staging / "update.zip"
        urllib.request.urlretrieve(asset_url, zip_path)

        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(staging)
        zip_path.unlink()

        # Внутри архива должна быть папка VoiceAssistant/
        new_app = staging / APP_NAME
        if not new_app.exists():
            print(f"[update] В архиве нет папки {APP_NAME}/")
            return False

        # 4. Пишем батник, который заменит папку и перезапустит приложение
        bat = staging / "apply_update.bat"
        bat_text = (
            "@echo off\r\n"
            "timeout /t 2 /nobreak >nul\r\n"
            f'cd /d "{staging}"\r\n'
            ":wait\r\n"
            f'tasklist /FI "IMAGENAME eq {APP_NAME}.exe" | find /I "{APP_NAME}.exe" >nul\r\n'
            "if not errorlevel 1 (\r\n"
            "    timeout /t 1 /nobreak >nul\r\n"
            "    goto wait\r\n"
            ")\r\n"
            f'if exist "{app_dir}-old" rmdir /s /q "{app_dir}-old"\r\n'
            f'move "{app_dir}" "{app_dir}-old"\r\n'
            f'move "{new_app}" "{app_dir}"\r\n'
            f'start "" "{app_dir}\\{APP_NAME}.exe"\r\n'
            "timeout /t 5 /nobreak >nul\r\n"
            f'rmdir /s /q "{app_dir}-old"\r\n'
            f'rmdir /s /q "{staging}"\r\n'
            "exit\r\n"
        )
        bat.write_text(bat_text, encoding="ascii")

        # 5. Запускаем батник отдельным процессом и выходим
        subprocess.Popen(
            ["cmd", "/c", str(bat)],
            creationflags=(
                subprocess.CREATE_NEW_PROCESS_GROUP
                | subprocess.DETACHED_PROCESS
            ),
        )
        print("[update] Апдейтер запущен. Завершаем текущий процесс...")
        return True

    except Exception as e:
        print(f"[update] Ошибка применения обновления: {e}")
        return False