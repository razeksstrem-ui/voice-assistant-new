"""
Точка входа приложения. Запускает uvicorn в фоне, открывает интерфейс
в Edge в режиме приложения (--app), проверяет обновления при старте.
"""
import multiprocessing
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

APP_NAME = "VoiceAssistant"
APP_VERSION = "1.0.0"
SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8000


def is_frozen() -> bool:
    return getattr(sys, "frozen", False)


def get_app_dir() -> Path:
    if is_frozen():
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


def run_server():
    import uvicorn
    from backend.main import app
    uvicorn.run(
        app,
        host=SERVER_HOST,
        port=SERVER_PORT,
        log_level="warning",
        access_log=False,
    )


def wait_for_server(timeout: float = 15.0):
    deadline = time.time() + timeout
    url = f"http://{SERVER_HOST}:{SERVER_PORT}/"
    while time.time() < deadline:
        try:
            urllib.request.urlopen(url, timeout=1)
            return True
        except Exception:
            time.sleep(0.3)
    return False


def open_in_browser_mode(url: str):
    """
    Открывает URL в Edge/Chrome в режиме приложения (без вкладок и адресной строки).
    Если ни один браузер не найден — открывает в браузере по умолчанию.
    """
    # Ищем Edge (стандартно на Windows 10/11)
    edge_candidates = [
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for exe in edge_candidates:
        if exe and os.path.exists(exe):
            subprocess.Popen([
                exe,
                f"--app={url}",
                "--window-size=880,760",
                "--disable-features=Translate,msEdgeSidebarV2",
                "--no-first-run",
                "--no-default-browser-check",
            ])
            return True

    # Если Edge не нашли — пробуем Chrome
    chrome_candidates = [
        shutil.which("chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for exe in chrome_candidates:
        if exe and os.path.exists(exe):
            subprocess.Popen([
                exe,
                f"--app={url}",
                "--window-size=880,760",
                "--no-first-run",
                "--no-default-browser-check",
            ])
            return True

    # Fallback — браузер по умолчанию
    import webbrowser
    webbrowser.open(url)
    return False


def main():
    multiprocessing.freeze_support()

    os.environ.setdefault("VA_DATA_DIR", str(get_app_dir()))

    # Проверка обновлений — только в собранном .exe
    if is_frozen():
        try:
            from updater import check_for_updates
            if check_for_updates():
                print("[launcher] Обновление применено, выходим.")
                time.sleep(1.5)
                sys.exit(0)
        except Exception as e:
            print(f"[launcher] Ошибка проверки обновлений: {e}")

    # Запуск сервера в фоновом потоке
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()

    if not wait_for_server():
        print("[launcher] Сервер не поднялся за 15 секунд. Выход.")
        sys.exit(1)

    url = f"http://{SERVER_HOST}:{SERVER_PORT}"
    opened_in_app_mode = open_in_browser_mode(url)

    if opened_in_app_mode:
        # Ждём, пока пользователь закроет окно Edge/Chrome в режиме приложения.
        # Просто держим процесс живым, пока сервер работает.
        print("[launcher] Приложение запущено. Закройте окно браузера, чтобы выйти.")
        try:
            server_thread.join()
        except KeyboardInterrupt:
            pass
    else:
        # Fallback: открыли во вкладке браузера, процесс можно закрывать
        print("[launcher] Открыто в браузере по умолчанию. Сервер продолжает работать.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()