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
APP_VERSION = "1.1.0"
SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8000


def is_frozen() -> bool:
    return getattr(sys, "frozen", False)


def get_app_dir() -> Path:
    if is_frozen():
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


def _setup_logging():
    if getattr(sys, "frozen", False) and (sys.stdout is None or sys.stderr is None):
        try:
            log_path = get_app_dir() / "voiceassistant.log"
            log_file = open(log_path, "a", encoding="utf-8", buffering=1)
            sys.stdout = log_file
            sys.stderr = log_file
        except Exception:
            pass


def run_server():
    import uvicorn
    from backend.main import app
    uvicorn.run(
        app,
        host=SERVER_HOST,
        port=SERVER_PORT,
        log_level="warning",
        access_log=False,
        log_config=None,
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
    """Открывает URL в Edge/Chrome в режиме приложения. Возвращает Popen или None."""
    profile_dir = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "VoiceAssistant" / "edge-profile"
    profile_dir.mkdir(parents=True, exist_ok=True)

    common_args = [
        f"--app={url}",
        "--window-size=880,760",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=Translate,msEdgeSidebarV2",
        f"--user-data-dir={profile_dir}",
    ]

    edge_candidates = [
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for exe in edge_candidates:
        if exe and os.path.exists(exe):
            return subprocess.Popen([exe] + common_args)

    chrome_candidates = [
        shutil.which("chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for exe in chrome_candidates:
        if exe and os.path.exists(exe):
            return subprocess.Popen([exe] + common_args)

    import webbrowser
    webbrowser.open(url)
    return None


def main():
    multiprocessing.freeze_support()
    _setup_logging()

    os.environ.setdefault("VA_DATA_DIR", str(get_app_dir()))

    if is_frozen():
        try:
            from updater import check_for_updates
            if check_for_updates():
                print("[launcher] Обновление применено, выходим.")
                time.sleep(1.5)
                sys.exit(0)
        except Exception as e:
            print(f"[launcher] Ошибка проверки обновлений: {e}")

    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()

    if not wait_for_server():
        print("[launcher] Сервер не поднялся за 15 секунд. Выход.")
        sys.exit(1)

    url = f"http://{SERVER_HOST}:{SERVER_PORT}"
    proc = open_in_browser_mode(url)

    if proc is not None:
        print("[launcher] Приложение запущено. Закройте окно браузера, чтобы выйти.")
        try:
            proc.wait()
        except KeyboardInterrupt:
            pass
        print("[launcher] Браузер закрыт, завершаем работу.")
        os._exit(0)
    else:
        print("[launcher] Открыто в браузере по умолчанию. Сервер работает.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()