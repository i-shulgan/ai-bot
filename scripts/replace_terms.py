"""Замена терминов Star Wars на вымышленные по словарю terms_map.json.

Логика:
- ключи применяются от длинных к коротким (чтобы "Death Star" заменился
  раньше, чем одиночные слова), по границам слов, с учётом регистра;
- для ключей, начинающихся со строчной буквы, автоматически добавляется
  вариант с заглавной ("lightsaber" -> "Lightsaber");
- замена применяется и к заголовку статьи — из него формируется имя файла,
  чтобы оригинальные названия не «протекали» через имена файлов.

Вход:  data/clean/<slug>.txt  (первая строка — "# <заголовок>")
Выход: knowledge_base/<новый-slug>.md

Дополнительно режим проверки: --check сканирует knowledge_base/ на остатки
исходных терминов (все ключи словаря) и печатает найденные утечки.

Запуск:
    python scripts/replace_terms.py          # замена
    python scripts/replace_terms.py --check  # проверка на утечки
"""

import json
import re
import sys
from pathlib import Path

CLEAN_DIR = Path("data/clean")
KB_DIR = Path("knowledge_base")
TERMS_PATH = Path("terms_map.json")


def load_terms() -> dict[str, str]:
    raw = json.loads(TERMS_PATH.read_text(encoding="utf-8"))
    raw.pop("_comment", None)
    expanded: dict[str, str] = {}
    for key, value in raw.items():
        expanded[key] = value
        if key[0].islower():  # авто-вариант с заглавной буквы
            cap_key = key[0].upper() + key[1:]
            expanded.setdefault(cap_key, value[0].upper() + value[1:])
    return expanded


def compile_rules(terms: dict[str, str]) -> list[tuple[re.Pattern, str]]:
    rules = []
    for key in sorted(terms, key=len, reverse=True):
        pattern = re.compile(rf"\b{re.escape(key)}\b")
        rules.append((pattern, terms[key]))
    return rules


def apply_rules(text: str, rules: list[tuple[re.Pattern, str]]) -> str:
    for pattern, replacement in rules:
        text = pattern.sub(replacement, text)
    return text


def slugify(title: str) -> str:
    slug = title.lower()
    slug = re.sub(r"[^a-z0-9]+", "_", slug)
    return slug.strip("_")


def replace_all() -> None:
    rules = compile_rules(load_terms())
    KB_DIR.mkdir(exist_ok=True)
    count = 0
    for path in sorted(CLEAN_DIR.glob("*.txt")):
        text = path.read_text(encoding="utf-8")
        new_text = apply_rules(text, rules)
        title = new_text.splitlines()[0].lstrip("# ").strip()
        out = KB_DIR / f"{slugify(title)}.md"
        out.write_text(new_text, encoding="utf-8")
        count += 1
        print(f"{path.name} -> {out.name}")
    print(f"Готово: {count} документов в {KB_DIR}/")


def check_leaks() -> int:
    # с учётом регистра: строчные "force", "resistance" — обычные слова,
    # а варианты с заглавной буквы уже добавлены в load_terms()
    terms = load_terms()
    patterns = {key: re.compile(rf"\b{re.escape(key)}\b") for key in terms}
    leaks = 0
    for path in sorted(KB_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        for key, pattern in patterns.items():
            hits = pattern.findall(text)
            if hits:
                leaks += len(hits)
                print(f"УТЕЧКА {path.name}: '{key}' x{len(hits)}")
    if leaks == 0:
        print("Утечек исходных терминов не найдено.")
    else:
        print(f"Всего утечек: {leaks}")
    return leaks


if __name__ == "__main__":
    if "--check" in sys.argv:
        sys.exit(1 if check_leaks() else 0)
    replace_all()
