"""
Простой NLU: скоринг команд по ключевым словам.
Не зависит от порядка слов, устойчив к лишним словам и опечаткам.
"""
import re

try:
    from rapidfuzz import fuzz
    _HAS_FUZZ = True
except ImportError:
    _HAS_FUZZ = False


# Каждая команда: список (слово, вес). Вес 1.0 — обязательное слово,
# 0.5 — вспомогательное. Команда срабатывает, если сумма весов
# совпавших слов ≥ 0.6 от суммы всех весов.
COMMANDS = {
    "weather": [
        ("погод", 1.0), ("температур", 0.5), ("градус", 0.5),
        ("дожд", 0.5), ("снег", 0.5), ("ветер", 0.5), ("прогноз", 0.7),
    ],
    "time": [
        ("час", 1.0), ("врем", 0.9), ("котор", 0.4), ("сейчас", 0.3),
    ],
    "date": [
        ("дата", 1.0), ("числ", 1.0), ("сегодня", 0.5), ("день", 0.4),
        ("какой", 0.3),
    ],
    "open_notepad": [
        ("блокнот", 1.0), ("откр", 0.5), ("запус", 0.5),
    ],
    "open_calc": [
        ("калькулятор", 1.0), ("кальк", 0.9), ("откр", 0.5), ("запус", 0.5),
    ],
    "open_browser": [
        ("браузер", 1.0), ("интернет", 0.7), ("откр", 0.5),
    ],
    "music_open": [
        ("музык", 1.0), ("включ", 0.4), ("откр", 0.4),
        ("яндекс", 0.3), ("запуст", 0.4),
    ],
    "music_playpause": [
        ("пауз", 1.0), ("плей", 1.0), ("продолж", 1.0), ("игра", 0.5),
    ],
    "music_next": [
        ("следующ", 0.7), ("трек", 1.0), ("песн", 1.0), ("переключ", 0.4),
    ],
    "volume_up": [
        ("громч", 1.0), ("прибав", 0.8), ("звук", 0.5), ("увелич", 0.5),
    ],
    "volume_down": [
        ("тиш", 1.0), ("убав", 0.8), ("звук", 0.5), ("уменьш", 0.5),
    ],
    "screenshot": [
        ("скриншот", 1.0), ("скрин", 0.9), ("снимок", 0.8), ("экран", 0.5),
    ],
    "lock": [
        ("заблок", 1.0), ("блокир", 1.0), ("компьютер", 0.5),
    ],
    "help": [
        ("помощ", 1.0), ("умееш", 0.8), ("команд", 0.5), ("список", 0.5),
    ],
    "search_web": [
        ("найд", 1.0), ("поиск", 0.8), ("интернет", 0.5), ("загугл", 1.0),
        ("поищи", 0.9),
    ],
    "reminder": [
        ("напомн", 1.0), ("напомин", 1.0), ("через", 0.3),
    ],
    "exit": [
        ("стоп", 1.0), ("пока", 1.0), ("выход", 1.0), ("заверш", 0.8),
    ],
}

# Стоп-слова: не влияют на скоринг
STOPWORDS = {
    "а", "и", "но", "же", "ли", "бы", "то", "это", "мне", "меня",
    "пожалуйста", "можно", "нужно", "надо", "давай", "скажи",
    "подскажи", "слушай", "эй", "джарвис", "пожалуйсто", "ка",
}

# Основа слова: убираем типичные русские окончания
_ENDINGS = (
    "иями", "ями", "ами", "ого", "его", "ому", "ему", "ыми", "ими",
    "ать", "ять", "ить", "еть", "уть", "оть", "ешь", "ишь", "ете",
    "ите", "ила", "ило", "или", "ала", "али", "ела", "ели",
    "ая", "яя", "ое", "ее", "ые", "ие", "ый", "ий", "ой", "ей",
    "ую", "юю", "ом", "ем", "ах", "ях", "ов", "ев",
    "а", "я", "о", "е", "у", "ю", "ы", "и", "ь", "й",
)


def normalize(text: str) -> str:
    text = text.lower().replace("ё", "е")
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def tokenize(text: str) -> list[str]:
    words = normalize(text).split()
    return [w for w in words if w not in STOPWORDS]


def stem(word: str) -> str:
    for end in _ENDINGS:
        if word.endswith(end) and len(word) - len(end) >= 3:
            return word[:-len(end)]
    return word


def _token_matches(token: str, keyword: str) -> bool:
    """Сравнивает токен с ключевым словом (по основе или fuzzy)."""
    t = stem(token)
    k = keyword

    if len(k) >= 4:
        # первые 4 символа совпадают — считаем совпадением
        if t[:4] == k[:4] or token[:4] == k[:4]:
            return True
        # fuzzy (если установлен rapidfuzz)
        if _HAS_FUZZ and len(token) >= 4 and len(k) >= 4:
            if fuzz.ratio(t[:6], k[:6]) >= 88:
                return True
    else:
        if token == k or t == k:
            return True
    return False


def score_command(tokens: list[str], keywords: list[tuple[str, float]]) -> float:
    """
    Считает, насколько токены соответствуют команде.
    Нормализует по МАКСИМАЛЬНОМУ весу, а не по сумме —
    чтобы одно сильное ключевое слово могло само сработать.
    """
    max_weight = max(w for _, w in keywords)
    if max_weight == 0:
        return 0.0

    matched = 0.0
    used = set()
    for keyword, weight in keywords:
        for i, token in enumerate(tokens):
            if i in used:
                continue
            if _token_matches(token, keyword):
                matched += weight
                used.add(i)
                break
    return matched / max_weight


def detect_command(text: str, threshold: float = 0.6) -> str | None:
    tokens = tokenize(text)
    if not tokens:
        return None

    best_name = None
    best_score = 0.0
    for name, keywords in COMMANDS.items():
        s = score_command(tokens, keywords)
        if s > best_score:
            best_score = s
            best_name = name

    if best_score >= threshold:
        return best_name
    return None