import json
import os

def _config_path() -> str:
    data_dir = os.environ.get("VA_DATA_DIR")
    if data_dir:
        return os.path.join(data_dir, "config.json")
    return os.path.join(os.path.dirname(__file__), "..", "config.json")


CONFIG_PATH = _config_path()

DEFAULT_CONFIG = {
    "wake_word_enabled": False,
    "openai_enabled": False,
    "openai_key": "",
    "voice_engine": "edge",
    "edge_voice": "ru-RU-DmitryNeural",
    "piper_model": "models/ru_RU-dmitry-medium.onnx",
}

def load_config() -> dict:
    if not os.path.exists(CONFIG_PATH):
        save_config(DEFAULT_CONFIG)
        return dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        for k, v in DEFAULT_CONFIG.items():
            cfg.setdefault(k, v)
        return cfg
    except Exception:
        save_config(DEFAULT_CONFIG)
        return dict(DEFAULT_CONFIG)

def save_config(cfg: dict):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)