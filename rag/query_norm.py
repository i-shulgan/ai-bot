"""Детерминированная нормализация вымышленных терминов в русском запросе.

Термины находятся по словарю алиасов, заменяются плейсхолдерами, текст
переводится LLM, затем плейсхолдеры восстанавливаются точными английскими
значениями. terms_map.json — авторитетный словарь: алиас применяется, только
если его значение есть в terms_map; при отсутствии/повреждении файла
нормализация безопасно отключается (бот работает на обычном переводе).
"""

import json
import re
import sys
from pathlib import Path

# Основа русского алиаса -> точный английский термин. Основа матчится по слову
# с любым кириллическим окончанием, покрывая склонения (Валет/Валеты/Валетов).
RU_ALIASES: dict[str, str] = {
    "лорен васкар": "Loren Vaskar",
    "обливион сфера": "Oblivion Sphere",
    "калтеон": "Caltheon",
    "зэмм": "Zemm",
    "валет": "Valeth",
    "морзет": "Morzeth",
    "эмберблейд": "emberblade",
    "гротан": "Grothan",
    "гровак": "Grovak",
    "мурквесс": "Murkvess",
    "дресмар": "Dresmar",
    "вантар": "Vantar",
    "лорен": "Loren",
    "васкар": "Vaskar",
    "доминион": "Dominion",
}

# плейсхолдер вида «Termph0» — выглядит как имя собственное, поэтому
# маленькая LLM реже его переводит/теряет, чем токен из сплошных заглавных
PLACEHOLDER = "Termph{}"
_PLACEHOLDER_RE = re.compile(r"\bTermph(\d+)\b", re.IGNORECASE)
CYRILLIC_RE = re.compile("[а-яА-ЯёЁ]")


def load_vocab(terms_path: Path) -> set[str]:
    """Множество допустимых вымышленных терминов из значений terms_map.json.

    Возвращает пустое множество, если файл отсутствует или повреждён
    (с предупреждением) — вызывающий код трактует это как «без глоссария».
    """
    if not terms_path.exists():
        print(f"[query_norm] terms_map не найден ({terms_path}); "
              f"нормализация терминов отключена", file=sys.stderr)
        return set()
    try:
        raw = json.loads(terms_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"[query_norm] terms_map повреждён ({exc}); "
              f"нормализация терминов отключена", file=sys.stderr)
        return set()
    raw.pop("_comment", None)
    vocab: set[str] = set()
    for value in raw.values():
        if not isinstance(value, str):
            continue
        vocab.add(value)
        for part in re.split(r"[\s/]", value):
            if part:
                vocab.add(part)
    return vocab


def _alias_pattern(stem: str) -> re.Pattern:
    """Регэксп для основы алиаса: по границам слов, с любым кир. окончанием,
    для фраз — слова через пробелы (тоже с окончаниями)."""
    words = stem.split()
    parts = [rf"{re.escape(w)}[а-яё]*" for w in words]
    return re.compile(r"\b" + r"\s+".join(parts) + r"\b", re.IGNORECASE)


class QueryNormalizer:
    def __init__(self, aliases: dict[str, str] | None = None,
                 vocab: set[str] | None = None):
        aliases = RU_ALIASES if aliases is None else aliases
        vocab = set() if vocab is None else vocab
        # алиас активен, только если его значение подтверждено terms_map;
        # пустой vocab -> нормализация выключена (безопасная деградация)
        active = {stem: en for stem, en in aliases.items()
                  if all(tok in vocab for tok in en.split())}
        # длинные фразы раньше коротких: «лорен васкар» до «лорен»/«васкар»
        ordered = sorted(active.items(),
                         key=lambda kv: (kv[0].count(" "), len(kv[0])),
                         reverse=True)
        self._rules = [(_alias_pattern(stem), en) for stem, en in ordered]

    @property
    def enabled(self) -> bool:
        return bool(self._rules)

    def mask(self, question: str) -> tuple[str, dict[str, str]]:
        """Заменяет известные термины плейсхолдерами.
        Возвращает (текст с плейсхолдерами, {плейсхолдер: англ. значение})."""
        masked = question
        mapping: dict[str, str] = {}
        for pattern, en in self._rules:
            if pattern.search(masked):
                ph = PLACEHOLDER.format(len(mapping))
                masked = pattern.sub(ph, masked)
                mapping[ph] = en
        return masked, mapping

    @staticmethod
    def restore(text: str, mapping: dict[str, str]) -> str:
        """Возвращает точные английские значения на месте плейсхолдеров."""
        for ph, en in mapping.items():
            ph_re = re.compile(rf"\b{ph}\b", re.IGNORECASE)
            present = bool(ph_re.search(text))
            text = ph_re.sub(en, text)
            # страховка: LLM потерял плейсхолдер — добавим термин в конец
            if not present and not re.search(rf"\b{re.escape(en)}\b", text):
                text = f"{text} {en}".strip()
        return _PLACEHOLDER_RE.sub("", text).strip()

    def normalize(self, question: str, translate_fn) -> str:
        """Латиница возвращается как есть (без перевода); русский текст
        переводится translate_fn, термины проходят через плейсхолдеры."""
        if not CYRILLIC_RE.search(question):
            return question
        masked, mapping = self.mask(question)
        translated = translate_fn(masked)
        return self.restore(translated, mapping)
