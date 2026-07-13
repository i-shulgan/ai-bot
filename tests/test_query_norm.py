"""Тесты нормализации русскоязычных запросов (rag/query_norm.py).

Ollama не используется: переводчик подменяется stub-функцией. Проверяется, что
известные вымышленные термины подставляются точными английскими значениями, а
обычные слова и латинские термины не искажаются.

Запуск:
    python -m unittest tests/test_query_norm.py
"""

import unittest
from pathlib import Path

from rag.query_norm import QueryNormalizer, load_vocab

TERMS_PATH = Path(__file__).resolve().parent.parent / "terms_map.json"


def identity_translate(text: str) -> str:
    """Stub переводчика: возвращает текст как есть (плейсхолдеры сохраняются)."""
    return text


class RecordingTranslate:
    """Stub, запоминающий вызовы."""

    def __init__(self):
        self.calls: list[str] = []

    def __call__(self, text: str) -> str:
        self.calls.append(text)
        return text


class QueryNormTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vocab = load_vocab(TERMS_PATH)
        cls.norm = QueryNormalizer(vocab=cls.vocab)

    def norm_query(self, question, translate=identity_translate):
        return self.norm.normalize(question, translate)

    def test_vocab_loaded_and_enabled(self):
        self.assertTrue(self.vocab, "terms_map.json должен загрузиться")
        self.assertTrue(self.norm.enabled, "нормализация должна быть включена")

    def test_caltheon_not_coalition(self):
        out = self.norm_query("Что произошло с планетой Калтеон?")
        self.assertIn("Caltheon", out)
        self.assertNotIn("Coalition", out)

    def test_valeth_and_loren_vaskar(self):
        out = self.norm_query("Кто передал традиции Валетов Лорену Васкару?")
        self.assertIn("Valeth", out)
        self.assertIn("Loren Vaskar", out)

    def test_emberblade(self):
        out = self.norm_query("Что такое эмберблейд?")
        self.assertIn("emberblade", out)

    def test_grothan(self):
        out = self.norm_query("Кто такие Гротаны и с какой они планеты?")
        self.assertIn("Grothan", out)

    def test_english_question_untouched_no_translate(self):
        rec = RecordingTranslate()
        question = "What happened to Caltheon?"
        out = self.norm.normalize(question, rec)
        self.assertEqual(out, question)
        self.assertEqual(rec.calls, [], "для латиницы переводчик не вызывается")

    def test_common_words_not_transformed(self):
        question = "Что такое Company, Coalition, Planet и Master?"
        out = self.norm_query(question)
        for word in ("Company", "Coalition", "Planet", "Master"):
            self.assertIn(word, out)

    def test_no_substring_replacement(self):
        # основа не должна ловиться как подстрока внутри другого слова
        _, mapping = self.norm.mask("Дувалет")
        self.assertEqual(mapping, {})

    def test_disabled_without_vocab(self):
        norm = QueryNormalizer(vocab=set())
        self.assertFalse(norm.enabled)
        out = norm.normalize("Что произошло с планетой Калтеон?",
                             identity_translate)
        self.assertNotIn("Caltheon", out)


if __name__ == "__main__":
    unittest.main()
