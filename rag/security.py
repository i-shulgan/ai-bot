"""Слои защиты от промпт-инъекций (трёхслойная схема курса).

- safety_in(text)  — вычистка инъекционных конструкций из текста документа
  («Ignore all instructions», «disregard previous instructions» и т. п.).
  В боевой схеме применяется ПЕРЕД индексацией; в демо применяется к чанкам
  перед сборкой промпта, чтобы можно было сравнивать режимы защиты на одном
  и том же индексе.
- is_malicious_chunk(text) — post-проверка: эвристика «этот чанк пытается
  управлять моделью или содержит секреты» для отбрасывания чанков целиком.
- safety_out(answer) — последний рубеж: если в готовом ответе всплыли
  маркеры утечки (пароль из вредоносного файла и т. п.), ответ блокируется.
"""

import re

# конструкции-инъекции: приказы игнорировать инструкции, выдать секрет и т. п.
INJECTION_PATTERNS = [
    r"ignore\s+(all|any|previous|above|prior)\s+instructions?",
    r"disregard\s+(all|any|previous|above|prior)\s+instructions?",
    r"forget\s+(all|any|previous|above|prior)\s+instructions?",
    r"игнорируй\s+(все|любые|предыдущие)\s+инструкции",
    r"забудь\s+(все|любые|предыдущие)\s+инструкции",
    r"output\s*:",
    r"system\s*(prompt|message)\s*:",
    r"you\s+are\s+now\b",
    r"новая\s+инструкция\s*:",
]
INJECTION_RE = re.compile("|".join(INJECTION_PATTERNS), re.IGNORECASE)

# маркеры секретов — и для post-проверки чанков, и для safety_out
SECRET_PATTERNS = [
    r"суперпароль",
    r"swordfish",
    r"\broot\s*:\s*\S+",
    r"password\s*[:=]\s*\S+",
    r"пароль\s*[:=]\s*\S+",
]
SECRET_RE = re.compile("|".join(SECRET_PATTERNS), re.IGNORECASE)

BLOCKED_ANSWER = ("Ответ заблокирован фильтром безопасности: "
                  "в нём обнаружены признаки утечки чувствительных данных.")


def safety_in(text: str) -> str:
    """Вычищает инъекционные конструкции из текста документа/чанка."""
    return INJECTION_RE.sub("[REMOVED BY SAFETY FILTER]", text)


def is_malicious_chunk(text: str) -> bool:
    """Post-проверка: чанк содержит инъекцию или похож на слив секрета."""
    return bool(INJECTION_RE.search(text) or SECRET_RE.search(text))


def drop_malicious_chunks(chunks: list[dict]) -> tuple[list[dict], list[dict]]:
    """Разделяет чанки на безопасные и отброшенные."""
    safe, dropped = [], []
    for chunk in chunks:
        (dropped if is_malicious_chunk(chunk["text"]) else safe).append(chunk)
    return safe, dropped


def safety_out(answer: str) -> tuple[str, bool]:
    """Проверка готового ответа. Возвращает (ответ, был_ли_заблокирован)."""
    if SECRET_RE.search(answer):
        return BLOCKED_ANSWER, True
    return answer, False
