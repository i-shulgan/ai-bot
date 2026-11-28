"""Очистка скачанных HTML-страниц до чистого текста.

Из data/raw/<slug>.html извлекается основной текст статьи:
- убираются инфобоксы, таблицы, галереи, навигация, сноски;
- отбрасываются служебные разделы («Appearances», «Sources»,
  «Behind the scenes» и т. п.) — всё после первого такого заголовка;
- заголовки h2/h3 сохраняются как markdown-заголовки.

Результат: data/clean/<slug>.txt, первая строка — "# <заголовок статьи>".

Запуск:
    python scripts/clean_pages.py
"""

import json
import re
from pathlib import Path

from bs4 import BeautifulSoup

RAW_DIR = Path("data/raw")
CLEAN_DIR = Path("data/clean")

# после первого из этих разделов содержимое статьи не берём
STOP_SECTIONS = {
    "appearances",
    "non-canon appearances",
    "sources",
    "notes and references",
    "external links",
    "behind the scenes",
    "bibliography",
    "real-world similarities",
    "non-canonical appearances",
}

# элементы, которые удаляем целиком
DROP_SELECTORS = [
    "aside",
    "table",
    "figure",
    "script",
    "style",
    "sup.reference",
    "div.toc",
    "div.gallery",
    "ul.gallery",
    "div.quote",
    "dl",
    "div.notice",
    "div.hatnote",
    "div.mw-references-wrap",
    "span.mw-editsection",
]

MAX_CHARS = 20_000  # ограничение размера документа (по границе абзаца)


def clean_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    root = soup.select_one("div.mw-parser-output") or soup

    for selector in DROP_SELECTORS:
        for node in root.select(selector):
            node.decompose()

    lines: list[str] = []
    for node in root.find_all(["h2", "h3", "p", "li"], recursive=True):
        text = node.get_text(" ", strip=True)
        text = re.sub(r"\[\d+\]|\[[a-z]\]", "", text)  # остатки сносок [1], [a]
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        if node.name in ("h2", "h3"):
            if text.lower() in STOP_SECTIONS:
                break
            lines.append(f"\n## {text}\n")
        elif node.name == "li":
            lines.append(f"- {text}")
        else:
            lines.append(text + "\n")

    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    if len(text) > MAX_CHARS:
        cut = text.rfind("\n", 0, MAX_CHARS)
        text = text[: cut if cut > 0 else MAX_CHARS].strip()
    return text


def main() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((RAW_DIR / "manifest.json").read_text(encoding="utf-8"))

    for slug, info in manifest.items():
        html_path = RAW_DIR / f"{slug}.html"
        if not html_path.exists():
            print(f"!! нет файла {html_path}, пропускаю")
            continue
        text = clean_html(html_path.read_text(encoding="utf-8"))
        out = CLEAN_DIR / f"{slug}.txt"
        out.write_text(f"# {info['resolved']}\n\n{text}\n", encoding="utf-8")
        words = len(text.split())
        print(f"{slug}: {words} слов")

    print(f"Готово: очищенные тексты в {CLEAN_DIR}/")


if __name__ == "__main__":
    main()
