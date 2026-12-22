import datetime
import os
import re
import subprocess
import threading
import time
import urllib.parse
import winreg

import pyautogui
import requests

from .nlu import detect_command


HELP_TEXT = (
    "Я умею: открыть блокнот, калькулятор, браузер; "
    "сказать погоду, время, дату; "
    "сделать громче или тише; "
    "открыть Яндекс Музыку, поставить на паузу, включить следующий трек; "
    "поставить напоминание; найти в интернете; "
    "сделать скриншот; заблокировать компьютер."
)


def is_yandex_music_installed() -> bool:
    """Проверяет, зарегистрирована ли URI-схема yandexmusic:// в реестре."""
    try:
        winreg.OpenKey(
            winreg.HKEY_CLASSES_ROOT,
            r"yandexmusic\shell\open\command",
        )
        return True
    except (FileNotFoundError, OSError):
        return False


def get_weather() -> str:
    try:
        r = requests.get("http://wttr.in/?format=j1&lang=ru", timeout=10)
        r.raise_for_status()
        cur = r.json()["current_condition"][0]
        desc = ""
        lang_ru = cur.get("lang_ru")
        if lang_ru:
            desc = lang_ru[0].get("value", "")
        return (
            f"Сейчас {cur['temp_C']} градусов, "
            f"ощущается как {cur.get('FeelsLikeC', cur['temp_C'])}. "
            f"Влажность {cur['humidity']} процентов. {desc}"
        ).strip()
    except Exception:
        return "Не удалось получить погоду. Проверьте интернет."


def take_screenshot() -> str:
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    pictures = os.path.join(os.path.expanduser("~"), "Pictures")
    os.makedirs(pictures, exist_ok=True)
    path = os.path.join(pictures, f"screenshot_{ts}.png")
    pyautogui.screenshot(path)
    return "Скриншот сохранён в папку Изображения."


def lock_pc() -> str:
    import ctypes
    ctypes.windll.user32.LockWorkStation()
    return "Блокирую компьютер."


def handle_command(text: str) -> str | None:
    cmd = detect_command(text)
    if cmd is None:
        return None

    if cmd == "help":
        return HELP_TEXT

    if cmd == "exit":
        return "__EXIT__"

    if cmd == "weather":
        return get_weather()

    if cmd == "time":
        now = datetime.datetime.now()
        return f"Сейчас {now.strftime('%H')} часов {now.strftime('%M')} минут."

    if cmd == "date":
        months = [
            "января", "февраля", "марта", "апреля", "мая", "июня",
            "июля", "августа", "сентября", "октября", "ноября", "декабря",
        ]
        weekdays = [
            "понедельник", "вторник", "среда", "четверг",
            "пятница", "суббота", "воскресенье",
        ]
        now = datetime.datetime.now()
        return (
            f"Сегодня {weekdays[now.weekday()]}, "
            f"{now.day} {months[now.month - 1]} {now.year} года."
        )

    if cmd == "open_notepad":
        subprocess.Popen("notepad.exe")
        return "Открываю блокнот."

    if cmd == "open_calc":
        subprocess.Popen("calc.exe")
        return "Открываю калькулятор."

    if cmd == "open_browser":
        os.startfile("https://ya.ru")
        return "Открываю браузер."

    if cmd == "music_open":
        if is_yandex_music_installed():
            os.startfile("yandexmusic://")
            return "Открываю Яндекс Музыку."
        os.startfile("https://music.yandex.ru/")
        return "Приложение не найдено. Открываю веб-версию Яндекс Музыки."

    if cmd == "music_playpause":
        pyautogui.press("playpause")
        return "Переключаю воспроизведение."

    if cmd == "music_next":
        pyautogui.press("nexttrack")
        return "Следующий трек."

    if cmd == "volume_up":
        for _ in range(5):
            pyautogui.press("volumeup")
        return "Сделал громче."

    if cmd == "volume_down":
        for _ in range(5):
            pyautogui.press("volumedown")
        return "Сделал тише."

    if cmd == "screenshot":
        return take_screenshot()

    if cmd == "lock":
        return lock_pc()

    if cmd == "search_web":
        query = text.lower()
        for w in ("найди в интернете", "найди", "поиск", "загугли", "поищи"):
            if w in query:
                query = query.replace(w, "", 1).strip()
                break
        if query:
            os.startfile(
                "https://ya.ru/search/?text=" + urllib.parse.quote(query)
            )
            return f"Ищу: {query}"
        return "Что именно найти?"

    if cmd == "reminder":
        m = re.search(r"через\s+(\d+)\s+(минут|час|секунд)", text.lower())
        if m:
            n = int(m.group(1))
            unit = m.group(2)
            if unit.startswith("час"):
                n *= 60
            elif unit.startswith("секунд"):
                n = max(1, n // 60)

            def _remind():
                time.sleep(n * 60)
                print(f"\n\u23f0 НАПОМИНАНИЕ: прошло {n} минут\n")

            threading.Thread(target=_remind, daemon=True).start()
            return f"Напомню через {n} минут."
        return "Скажите, например: напомни через 10 минут."

    return None