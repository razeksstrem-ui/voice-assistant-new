import json
import os
import queue
import re
import sys
import threading
import time

import sounddevice as sd
from vosk import KaldiRecognizer, Model, SetLogLevel

SetLogLevel(-1)

_wake_enabled = False
_wake_loop = None
_wake_queue = None
_thread = None
_running = False
_model_loaded = False
_model = None
_mic_busy = False
_mic_busy_until = 0.0
_pause_until = 0.0
_last_wake = 0.0

_audio_queue = queue.Queue()

WAKE_VARIANTS = {
    "нова", "нов", "новки", "нва", "новочка", "новка",
    "нава", "nova", "новенькая", "новый", "новая",
}

_WAKE_RE = re.compile(
    r"\b(?:нова|нов|новки|нва|новочка|новка|нава|nova)\b",
    re.IGNORECASE,
)


def _find_vosk_model_dir():
    candidates = []
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
        candidates += [
            os.path.join(base, "models", "vosk-model-small-ru-0.22"),
            os.path.join(base, "_internal", "models", "vosk-model-small-ru-0.22"),
            os.path.join(base, "_internal", "models"),
            os.path.join(base, "models"),
        ]
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        candidates += [
            os.path.join(base, "models", "vosk-model-small-ru-0.22"),
            os.path.join(base, "models"),
        ]

    for p in candidates:
        if os.path.isdir(p) and (
            os.path.isfile(os.path.join(p, "am", "final.mdl"))
            or os.path.isfile(os.path.join(p, "conf", "model.conf"))
        ):
            return p

    for root in candidates:
        if os.path.isdir(root):
            for name in os.listdir(root):
                if name.startswith("vosk-model"):
                    p = os.path.join(root, name)
                    if os.path.isdir(p) and os.path.isfile(os.path.join(p, "am", "final.mdl")):
                        return p
    return None


def _load_model():
    path = _find_vosk_model_dir()
    if not path:
        raise RuntimeError(
            "Не найдена Vosk-модель. Скачайте vosk-model-small-ru-0.22 в папку models/"
        )
    print(f"[wake] Vosk модель: {path}")
    return Model(path)


def _make_recognizer(model):
    try:
        grammar_words = list(WAKE_VARIANTS) + ["эй", "хей", "[unk]"]
        grammar = json.dumps(grammar_words, ensure_ascii=False)
        rec = KaldiRecognizer(model, 16000, grammar)
    except Exception as e:
        print(f"[wake] Грамматика не поддержана ({e}), свободное распознавание")
        rec = KaldiRecognizer(model, 16000)
    rec.SetWords(True)
    return rec


def _is_wake(text: str) -> bool:
    if not text:
        return False
    t = text.lower().replace("ё", "е")
    t = re.sub(r"[^\w\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        return False
    if _WAKE_RE.search(t):
        return True
    return any(w in t.split() for w in WAKE_VARIANTS)


def _audio_callback(indata, frames, time_info, status):
    if status:
        print(f"[wake] audio status: {status}")
    _audio_queue.put(bytes(indata))


def _trigger():
    global _last_wake, _pause_until
    now = time.time()
    if now - _last_wake < 2.0:
        return
    _last_wake = now
    _pause_until = now + 2.0
    print("[wake] Сработало: Nova")
    if _wake_loop and _wake_queue:
        _wake_loop.call_soon_threadsafe(_wake_queue.put_nowait, "wake")


def _run():
    global _running, _model_loaded, _model, _pause_until, _mic_busy, _mic_busy_until
    if _model is None:
        try:
            _model = _load_model()
            _model_loaded = True
            print("[wake] Модель загружена успешно.")
        except Exception as e:
            print(f"[wake] Не удалось загрузить Vosk: {e}")
            return

    print("[wake] Поток запущен. Ожидаю включения в настройках...")

    while _running:
        if not _wake_enabled:
            time.sleep(0.4)
            continue

        if _mic_busy and time.time() > _mic_busy_until:
            _mic_busy = False
            _mic_busy_until = 0.0
            print("[wake] mic_busy auto-reset по таймауту")

        if _mic_busy or time.time() < _pause_until:
            time.sleep(0.25)
            continue

        try:
            with sd.RawInputStream(
                samplerate=16000,
                blocksize=4000,
                dtype="int16",
                channels=1,
                callback=_audio_callback,
            ):
                print("[wake] Слушаю wake word...")
                rec = _make_recognizer(_model)
                chunk_idx = 0
                while (_running and _wake_enabled
                       and not _mic_busy
                       and time.time() >= _pause_until):
                    try:
                        data = _audio_queue.get(timeout=0.5)
                    except queue.Empty:
                        continue
                    if not data:
                        continue
                    chunk_idx += 1

                    if rec.AcceptWaveform(data):
                        res = json.loads(rec.Result())
                        if _is_wake(res.get("text", "")):
                            _trigger()
                            rec.Reset()
                    else:
                        if chunk_idx % 2 == 0:
                            part = json.loads(rec.PartialResult()).get("partial", "")
                            if _is_wake(part):
                                _trigger()
                                rec.Reset()
        except Exception as e:
            print(f"[wake] Ошибка аудиопотока: {e}")
            time.sleep(1)


def start(loop, wake_queue):
    global _wake_loop, _wake_queue, _thread, _running
    _wake_loop = loop
    _wake_queue = wake_queue
    if _thread is None or not _thread.is_alive():
        _running = True
        _thread = threading.Thread(target=_run, daemon=True)
        _thread.start()


def set_enabled(value: bool):
    global _wake_enabled
    _wake_enabled = value
    print(f"[wake] set_enabled({value})")


def set_mic_busy(value: bool):
    global _mic_busy, _mic_busy_until
    if _mic_busy == value:
        return
    _mic_busy = value
    if value:
        _mic_busy_until = time.time() + 25.0
    else:
        _mic_busy_until = 0.0
    print(f"[wake] mic_busy={value}")


def is_supported() -> bool:
    return _model_loaded


def is_active() -> bool:
    return _wake_enabled and _model_loaded and _thread is not None and _thread.is_alive()