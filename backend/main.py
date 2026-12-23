import asyncio
import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, Response

from .commands import handle_command
from .config import load_config, save_config
from .openai_client import ask_openai, is_openai_enabled
from .tts import synthesize_piper
from . import wake_word

app = FastAPI(title="Nova Voice Assistant")

_wake_queue = None


async def process_command(text: str) -> str:
    from .nlu import detect_command
    cmd = detect_command(text)
    print(f"[nlu] '{text}' → {cmd}")

    answer = handle_command(text)
    if answer is not None:
        return answer

    if is_openai_enabled():
        return await ask_openai(text)

    return "Не понял команду. Скажите «помощь», чтобы узнать, что я умею."


@app.on_event("startup")
async def startup():
    global _wake_queue
    cfg = load_config()
    loop = asyncio.get_running_loop()
    _wake_queue = asyncio.Queue()

    wake_word.start(loop, _wake_queue)
    wake_word.set_enabled(bool(cfg.get("wake_word_enabled")))

    for _ in range(50):
        if wake_word.is_supported():
            break
        await asyncio.sleep(0.1)

    print("=" * 60)
    print("Nova Voice Assistant запущен: http://127.0.0.1:8000")
    print(f"Wake word: supported={wake_word.is_supported()}, enabled={cfg.get('wake_word_enabled')}")
    print(f"OpenAI: {'включён' if is_openai_enabled() else 'выключен'}")
    print(f"Голос: {cfg.get('voice_engine', 'piper')} / {cfg.get('piper_voice', 'dmitri')} / speed={cfg.get('piper_speed', 1.0)}")
    print("=" * 60)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    wake_task = None

    try:
        async def wake_pusher():
            while True:
                try:
                    await asyncio.wait_for(_wake_queue.get(), timeout=1.0)
                    await websocket.send_json({"type": "wake"})
                except asyncio.TimeoutError:
                    continue
                except Exception:
                    break

        wake_task = asyncio.create_task(wake_pusher())

        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")

            if msg_type == "mic_busy":
                wake_word.set_mic_busy(True)
                continue

            if msg_type == "mic_free":
                wake_word.set_mic_busy(False)
                continue

            if msg_type == "command":
                text = data.get("text", "").strip()
                if not text:
                    continue
                await websocket.send_json({"type": "thinking"})
                answer = await process_command(text)
                await websocket.send_json({"type": "answer", "text": answer})

    except WebSocketDisconnect:
        pass
    finally:
        if wake_task:
            wake_task.cancel()
        wake_word.set_mic_busy(False)


@app.get("/api/settings")
async def get_settings():
    cfg = load_config()
    key = cfg.get("openai_key", "")
    masked = ""
    if len(key) > 10:
        masked = f"{key[:6]}\u2026{key[-4:]}"
    return {
        "wake_word_enabled": bool(cfg.get("wake_word_enabled")),
        "openai_enabled": bool(cfg.get("openai_enabled")),
        "openai_key_masked": masked,
        "wake_word_supported": wake_word.is_supported(),
        "voice_engine": cfg.get("voice_engine", "piper"),
        "piper_voice": cfg.get("piper_voice", "dmitri"),
        "piper_speed": float(cfg.get("piper_speed", 1.0)),
    }


@app.post("/api/settings")
async def update_settings(data: dict):
    cfg = load_config()

    if "wake_word_enabled" in data:
        value = bool(data["wake_word_enabled"])
        cfg["wake_word_enabled"] = value
        wake_word.set_enabled(value)

    if "openai_enabled" in data:
        cfg["openai_enabled"] = bool(data["openai_enabled"])

    if "openai_key" in data and data["openai_key"].strip():
        cfg["openai_key"] = data["openai_key"].strip()

    if "voice_engine" in data:
        cfg["voice_engine"] = str(data["voice_engine"])

    if "piper_voice" in data and data["piper_voice"]:
        cfg["piper_voice"] = str(data["piper_voice"])

    if "piper_speed" in data:
        try:
            cfg["piper_speed"] = float(data["piper_speed"])
        except (TypeError, ValueError):
            pass

    save_config(cfg)
    return {"ok": True}


@app.get("/api/tts")
async def tts_endpoint(text: str):
    cfg = load_config()
    if cfg.get("voice_engine", "piper") == "browser":
        return Response(status_code=204)
    voice = cfg.get("piper_voice", "dmitri")
    speed = float(cfg.get("piper_speed", 1.0))
    audio = await synthesize_piper(text, voice, speed)
    if not audio:
        return Response(status_code=204)
    return Response(content=audio, media_type="audio/wav")


@app.get("/", response_class=HTMLResponse)
async def index():
    path = os.path.join(
        os.path.dirname(__file__), "..", "frontend", "index.html"
    )
    with open(path, "r", encoding="utf-8") as f:
        return HTMLResponse(f.read())