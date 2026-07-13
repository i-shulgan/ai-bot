"""Проверка доступности словаря нормализации (в т.ч. внутри Docker-образа).

Подтверждает, что terms_map.json на месте, vocab непустой, нормализатор
включён и подстановка терминов работает — без Ollama, без загрузки LLM и без
REPL. Путь берётся из TERMS_MAP (как в rag/pipeline.py).

Локально:   python scripts/check_terms_map.py
В контейнере (образ содержит только rag/ и terms_map.json — скрипт подаётся
через stdin):
    docker compose run --rm -T --entrypoint python bot - < scripts/check_terms_map.py
"""

import os
import sys
from pathlib import Path

# каталог запуска (корень репо локально / /app в контейнере) — чтобы пакет rag
# импортировался и при прямом запуске файла, и при подаче через stdin
sys.path.insert(0, os.getcwd())

from rag.query_norm import QueryNormalizer, load_vocab

TERMS_PATH = Path(os.environ.get("TERMS_MAP", "terms_map.json"))


def main() -> int:
    assert TERMS_PATH.exists(), f"terms_map не найден: {TERMS_PATH}"
    vocab = load_vocab(TERMS_PATH)
    assert vocab, "load_vocab вернул пустой набор"
    norm = QueryNormalizer(vocab=vocab)
    assert norm.enabled, "QueryNormalizer выключен (enabled == False)"

    out = norm.normalize("Что произошло с планетой Калтеон?", lambda t: t)
    assert "Caltheon" in out, f"нет 'Caltheon' в: {out!r}"
    assert "Coalition" not in out, f"'Coalition' просочился в: {out!r}"

    print(f"OK: {TERMS_PATH} доступен, терминов в vocab: {len(vocab)}, "
          f"нормализация включена; проверка Калтеон -> {out!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
