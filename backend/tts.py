import asyncio
import io
import os
import sys
import wave

import numpy as np
import sherpa_onnx

_tts_cache = {}


def _find_piper_dir(voice_name: str) -> str | None:
    """Ищет папку модели Piper для указанного голоса (dmitri / irina)."""
    folder = f"vits-piper-ru_RU-{voice_name}-medium"
    bases = []
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
        bases += [
            os.path.join(base, "_internal", "models"),
            os.path.join(base, "models"),
        ]
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        bases.append(os.path.join(base, "models"))

    for b in bases:
        if not os.path.isdir(b):
            continue
        p = os.path.join(b, folder)
        if os.path.isdir(p):
            return p
        for name in os.listdir(b):
            low = name.lower()
            if "piper" in low and voice_name.lower() in low:
                cand = os.path.join(b, name)
                if os.path.isdir(cand):
                    return cand
    return None


def _load_tts(voice_name: str):
    if voice_name in _tts_cache:
        return _tts_cache[voice_name]

    model_dir = _find_piper_dir(voice_name)
    if not model_dir:
        raise RuntimeError(
            f"Не найдена модель Piper для голоса '{voice_name}'. "
            f"Ожидается папка vits-piper-ru_RU-{voice_name}-medium в models/"
        )

    onnx_files = [
        f for f in os.listdir(model_dir)
        if f.lower().endswith(".onnx")
    ]
    if not onnx_files:
        raise RuntimeError(f"В {model_dir} нет .onnx файла")
    onnx_path = os.path.abspath(os.path.join(model_dir, onnx_files[0]))
    tokens_path = os.path.abspath(os.path.join(model_dir, "tokens.txt"))
    data_dir = os.path.abspath(os.path.join(model_dir, "espeak-ng-data")) + os.sep

    fsts = []
    for f in ("phone.fst", "date.fst", "number.fst", "new_heteronym.fst"):
        p = os.path.join(model_dir, f)
        if os.path.exists(p):
            fsts.append(p)
    rule_fsts = ",".join(fsts) if fsts else ""

    print(f"[tts] Загружаю Piper: {model_dir}")
    config = sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(
            vits=sherpa_onnx.OfflineTtsVitsModelConfig(
                model=onnx_path,
                tokens=tokens_path,
                data_dir=data_dir,
            ),
            provider="cpu",
            num_threads=2,
        ),
        rule_fsts=rule_fsts,
    )
    tts = sherpa_onnx.OfflineTts(config)
    _tts_cache[voice_name] = tts
    return tts


def _synthesize_sync(text: str, voice_name: str, speed: float) -> bytes:
    tts = _load_tts(voice_name)
    audio = tts.generate(text, sid=0, speed=float(speed))
    samples = np.asarray(audio.samples, dtype=np.float32)
    if samples.size == 0:
        return b""

    samples = np.clip(samples, -1.0, 1.0)
    pcm16 = (samples * 32767.0).astype(np.int16)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(audio.sample_rate)
        wf.writeframes(pcm16.tobytes())
    return buf.getvalue()


async def synthesize_piper(text: str, voice_name: str = "dmitri", speed: float = 1.0) -> bytes:
    """Офлайн-нейросетевой синтез Piper. Возвращает WAV-байты."""
    try:
        result = await asyncio.to_thread(_synthesize_sync, text, voice_name, speed)
        if result:
            return result
    except Exception as e:
        print(f"[tts] Ошибка Piper ({voice_name}): {e}")

    if voice_name != "irina":
        try:
            print("[tts] Пробую fallback на irina")
            return await asyncio.to_thread(_synthesize_sync, text, "irina", speed)
        except Exception as e:
            print(f"[tts] Fallback irina тоже не сработал: {e}")
    return b""