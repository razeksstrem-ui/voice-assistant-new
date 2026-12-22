import os
import queue
import sys
import threading
import time

import numpy as np
import sounddevice as sd

_wake_enabled = False
_wake_loop = None
_wake_queue = None
_thread = None
_running = False
_model_loaded = False
_model = None
_mic_busy = False
_pause_until = 0.0
_min_pause = 3.0

_audio_queue = queue.Queue()


def _find_models_dir():
    candidates = []
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
        candidates.append(os.path.join(base, "models"))
        candidates.append(os.path.join(base, "_internal", "models"))
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        candidates.append(os.path.join(base, "models"))
    try:
        import openwakeword
        candidates.append(os.path.join(
            os.path.dirname(openwakeword.__file__), "resources", "models"))
    except Exception:
        pass
    for p in candidates:
        if os.path.isdir(p) and any(f.endswith(".onnx") for f in os.listdir(p)):
            return p
    return None


def _load_model():
    from openwakeword.model import Model
    models_dir = _find_models_dir()
    if not models_dir:
        raise RuntimeError("Не найдена папка с .onnx моделями openWakeWord")
    print(f"[wake] Папка моделей: {models_dir}")

    files = os.listdir(models_dir)
    wake_files = [f for f in files
                  if f.lower().endswith(".onnx") and "jarvis" in f.lower()]
    if not wake_files:
        wake_files = [f for f in files
                      if f.lower().endswith(".onnx")
                      and f not in ("melspectrogram.onnx", "embedding_model.onnx")]
    if not wake_files:
        raise RuntimeError("В папке нет wake word моделей")

    wake_paths = [os.path.join(models_dir, f) for f in wake_files]
    melspec_path = os.path.join(models_dir, "melspectrogram.onnx")
    embedding_path = os.path.join(models_dir, "embedding_model.onnx")

    print(f"[wake] Загружаю: {wake_paths}")
    return Model(
        wakeword_models=wake_paths,
        melspec_model_path=melspec_path,
        embedding_model_path=embedding_path,
        inference_framework="onnx",
    )


def _audio_callback(indata, frames, time_info, status):
    if status:
        print(f"[wake] audio status: {status}")
    _audio_queue.put(bytes(indata))


def _run():
    global _running, _model_loaded, _model, _pause_until
    if _model is None:
        try:
            _model = _load_model()
            _model_loaded = True
            print("[wake] Модель загружена успешно.")
        except Exception as e:
            print(f"[wake] Не удалось загрузить openWakeWord: {e}")
            return

    print("[wake] Поток запущен. Ожидаю включения в настройках...")
    buffer = np.zeros(1280, dtype=np.int16)

    while _running:
        if not _wake_enabled:
            time.sleep(0.5)
            continue
        if _mic_busy or time.time() < _pause_until:
            time.sleep(0.3)
            continue

        try:
            with sd.RawInputStream(
                samplerate=16000, blocksize=1280, dtype="int16",
                channels=1, callback=_audio_callback,
            ):
                print("[wake] Слушаю wake word...")
                while (_running and _wake_enabled
                       and not _mic_busy
                       and time.time() >= _pause_until):
                    try:
                        data = _audio_queue.get(timeout=0.5)
                    except queue.Empty:
                        continue
                    arr = np.frombuffer(data, dtype=np.int16)
                    if len(arr) == 0:
                        continue
                    buffer = np.roll(buffer, -len(arr))
                    buffer[-len(arr):] = arr

                    predictions = _model.predict(buffer)
                    for name, score in predictions.items():
                        if score > 0.4:   # сниженный порог
                            print(f"[wake] Сработало: {name} ({score:.2f})")
                            if _wake_loop and _wake_queue:
                                _wake_loop.call_soon_threadsafe(
                                    _wake_queue.put_nowait, "wake")
                            _pause_until = time.time() + _min_pause
                            break
                    if time.time() < _pause_until:
                        break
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
    global _mic_busy
    _mic_busy = value
    print(f"[wake] mic_busy={value}")


def is_supported() -> bool:
    return _model_loaded


def is_active() -> bool:
    return _wake_enabled and _model_loaded and _thread is not None and _thread.is_alive()