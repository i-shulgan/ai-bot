"""Автогенерация вымышленных замен для остаточных имён собственных Star Wars.

Задание прямо разрешает генерацию имён («faker, randomword, uuid4, slugify»).
Здесь для каждого обнаруженного детектором (find_sw_terms) имени собственного,
которого ещё нет в terms_map.json, детерминированно (по md5 от исходного слова —
чтобы повторные запуски давали тот же результат) генерируется вымышленное имя из
слоговых пулов. Ручные замены в terms_map.json сохраняются и имеют приоритет.

Порядок работы (итеративно):
1. python scripts/gen_replacements.py --preview   # показать, что будет добавлено
2. перенести ошибочные (обычные слова) в COMMON в find_sw_terms.py
3. python scripts/gen_replacements.py             # дописать в terms_map.json
4. python scripts/replace_terms.py && python scripts/find_sw_terms.py

Порог частоты задаётся --min (по умолчанию 1 — берём все кандидатуры).
"""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from find_sw_terms import (
    CANDIDATE_RE,
    COMMON,
    KB_DIR,
    TERMS_PATH,
    english_words,
    fictional_terms,
    is_known,
    normalize,
)

ONSETS = ["v", "k", "th", "dr", "z", "br", "gr", "sk", "tr", "n", "m", "r",
          "s", "l", "d", "t", "kh", "vr", "ph", "gl", "b", "f", "h", "j"]
NUCLEI = ["a", "e", "o", "u", "i", "ae", "or", "en", "ar", "el", "ir", "un",
          "an", "al", "om", "ur", "os", "in"]
CODAS = ["n", "r", "x", "k", "l", "th", "s", "v", "m", "", "", ""]


def gen_name(token: str) -> str:
    """Детерминированное вымышленное имя того же 'типа', что и исходное.

    Чистое, произносимое имя из 2–3 слогов; согласованность форм
    множественного числа обеспечивается на уровне main().
    """
    h = hashlib.md5(token.encode()).digest()
    # алфавитно-цифровые обозначения (DS-1, RZ-1T) -> код в том же духе
    if any(ch.isdigit() for ch in token):
        letters = "VKZXTRNML"
        a = letters[h[0] % len(letters)]
        b = letters[h[1] % len(letters)]
        num = h[2] % 90 + 10
        tail = "" if h[3] % 2 else letters[h[4] % len(letters)]
        return f"{a}{b}{num}{tail}"
    syllables = 2 if len(token) <= 7 else 3
    out = ""
    for i in range(syllables):
        o = ONSETS[h[(i * 2) % len(h)] % len(ONSETS)]
        n = NUCLEI[h[(i * 2 + 1) % len(h)] % len(NUCLEI)]
        out += o + n
    # одна финальная согласная, чтобы имя не оканчивалось на гласную всегда
    out += CODAS[h[-1] % len(CODAS)]
    return out.capitalize()


def collect_candidates(min_count: int) -> list[str]:
    known = fictional_terms() | COMMON
    eng = english_words()
    counter: Counter = Counter()
    for path in KB_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        for match in CANDIDATE_RE.findall(text):
            for raw_token in re.split(r"[- ]", match):
                token = normalize(raw_token)
                if is_known(token, known, eng):
                    continue
                counter[token] += 1
    return [t for t, c in counter.most_common() if c >= min_count]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=1)
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args()

    raw = json.loads(TERMS_PATH.read_text(encoding="utf-8"))
    candidates = collect_candidates(args.min)

    used_values = {v.lower() for k, v in raw.items() if k != "_comment"}
    candidate_set = set(candidates)
    additions: dict[str, str] = {}

    def resolve(token: str) -> str:
        if token in raw:
            return raw[token]
        if token in additions:
            return additions[token]
        # согласованное множественное число: 'Trandoshans' -> <ед.ч.> + 's'
        if token.endswith("s") and (token[:-1] in candidate_set
                                    or token[:-1] in raw):
            singular = resolve(token[:-1])
            name = singular + "s"
        else:
            name = gen_name(token)
            salt = 0
            while name.lower() in used_values:  # избегаем коллизий
                salt += 1
                name = gen_name(token + "#" * salt)
        # строчный исходный термин (coaxium, krayt) -> строчная замена,
        # чтобы читаемость в середине предложения сохранялась; replace_terms
        # сам добавит вариант с заглавной буквы для начала предложения
        if token.islower():
            name = name.lower()
        used_values.add(name.lower())
        additions[token] = name
        return name

    # сначала одиночные формы, потом множественные — для согласованности
    for token in sorted(candidates, key=len):
        resolve(token)

    print(f"Кандидатов: {len(candidates)}, новых замен: {len(additions)}")
    if args.preview:
        for k, v in sorted(additions.items()):
            print(f"  {k:22} -> {v}")
        return

    # дописываем в конец словаря, сохраняя порядок ручных замен
    merged = {k: v for k, v in raw.items()}
    merged.update(additions)
    TERMS_PATH.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Записано в {TERMS_PATH}: всего {len(merged) - 1} замен")


if __name__ == "__main__":
    main()
