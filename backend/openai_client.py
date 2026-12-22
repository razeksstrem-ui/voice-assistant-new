import requests

from .config import load_config


def is_openai_enabled() -> bool:
    cfg = load_config()
    return bool(cfg.get("openai_enabled")) and bool(cfg.get("openai_key", "").strip())


async def ask_openai(prompt: str) -> str:
    cfg = load_config()
    api_key = cfg.get("openai_key", "").strip()
    if not api_key:
        return "OpenAI включён, но ключ не указан."

    try:
        r = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": "gpt-4o-mini",
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Ты — краткий голосовой помощник. "
                            "Отвечай 1–2 предложениями, без списков и форматирования."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=30,
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()
    except requests.HTTPError as e:
        code = e.response.status_code if e.response is not None else "?"
        if code == 401:
            return "Неверный ключ OpenAI."
        if code == 429:
            return "Превышен лимит запросов OpenAI."
        return f"Ошибка OpenAI (код {code})."
    except Exception:
        return "Не удалось связаться с OpenAI."