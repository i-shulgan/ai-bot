"""Скачивание страниц базы знаний с starwars.fandom.com через MediaWiki API.

Для каждой страницы из списка PAGES запрашивается отрендеренный HTML
(action=parse) и сохраняется в data/raw/<slug>.html. Дополнительно пишется
manifest.json с соответствием "запрошенный заголовок -> итоговый заголовок"
(API сам разрешает редиректы).

Запуск:
    python scripts/download_pages.py
"""

import json
import re
import time
from pathlib import Path

import requests

API_URL = "https://starwars.fandom.com/api.php"
HEADERS = {"User-Agent": "student-rag-project/1.0 (educational, low-volume)"}
DELAY_SECONDS = 1.0

RAW_DIR = Path("data/raw")

# 44 сущности: персонажи, планеты, техника/оружие, расы, организации, события
PAGES = [
    # персонажи
    "Luke Skywalker",
    "Anakin Skywalker",
    "Leia Organa",
    "Han Solo",
    "Chewbacca",
    "Obi-Wan Kenobi",
    "Yoda",
    "Darth Sidious",
    "R2-D2",
    "C-3PO",
    "Boba Fett",
    "Lando Calrissian",
    "Padmé Amidala",
    "Darth Maul",
    "Dooku",
    "Mace Windu",
    "Qui-Gon Jinn",
    "Ahsoka Tano",
    "Wilhuff Tarkin",
    "Grievous",
    # планеты и локации
    "Tatooine",
    "Coruscant",
    "Hoth",
    "Endor",
    "Naboo",
    "Dagobah",
    "Alderaan",
    "Mustafar",
    "Kashyyyk",
    "Bespin",
    # техника, корабли, оружие
    "Death Star",
    "Millennium Falcon",
    "X-wing starfighter",
    "TIE/ln space superiority starfighter",
    "Lightsaber",
    "Star Destroyer",
    "Hyperdrive",
    # расы
    "Wookiee",
    "Ewok",
    # организации, концепции, события
    "The Force",
    "Jedi",
    "Sith",
    "Galactic Empire",
    "Clone Wars",
]


def slugify(title: str) -> str:
    slug = title.lower()
    slug = re.sub(r"[^a-z0-9]+", "_", slug)
    return slug.strip("_")


def fetch_page(title: str) -> tuple[str, str]:
    """Возвращает (итоговый заголовок, HTML статьи)."""
    params = {
        "action": "parse",
        "page": title,
        "prop": "text",
        "format": "json",
        "redirects": 1,
    }
    for attempt in range(5):
        resp = requests.get(API_URL, params=params, headers=HEADERS, timeout=30)
        if resp.status_code < 500:
            break
        wait = 2 ** (attempt + 1)
        print(f"    {resp.status_code} от сервера, повтор через {wait} с...")
        time.sleep(wait)
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise RuntimeError(f"{title}: {data['error'].get('info')}")
    parse = data["parse"]
    return parse["title"], parse["text"]["*"]


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for i, title in enumerate(PAGES, 1):
        slug = slugify(title)
        out_path = RAW_DIR / f"{slug}.html"
        if out_path.exists():
            print(f"[{i:2}/{len(PAGES)}] {title} — уже скачано, пропускаю")
            continue
        resolved, html = fetch_page(title)
        out_path.write_text(html, encoding="utf-8")
        manifest[slug] = {"requested": title, "resolved": resolved}
        print(f"[{i:2}/{len(PAGES)}] {title} -> {resolved} ({len(html)} bytes)")
        time.sleep(DELAY_SECONDS)

    manifest_path = RAW_DIR / "manifest.json"
    if manifest_path.exists():
        old = json.loads(manifest_path.read_text(encoding="utf-8"))
        old.update(manifest)
        manifest = old
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Готово: {len(manifest)} страниц, манифест в {manifest_path}")


if __name__ == "__main__":
    main()
