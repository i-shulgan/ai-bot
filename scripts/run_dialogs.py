"""Прогон демонстрационных диалогов через RAG-пайплайн.

5 вопросов с ответом из базы + 2 вопроса, на которые бот должен честно
ответить «я не знаю». Результаты печатаются и пишутся в logs/dialogs.log.

Запуск:
    python scripts/run_dialogs.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot import log_dialog
from rag.pipeline import RagPipeline

QUESTIONS = [
    # ответ есть в базе
    "Кто передал традиции Валетов Лорену Васкару?",
    "Что такое эмберблейд и кто им сражается?",
    "Что произошло с планетой Калтеон?",
    "На какой планете жил Зэмм в изгнании?",
    "Кто такие Гротаны и с какой они планеты?",
    # ответа в базе нет — ожидаем честное «я не знаю»
    "Какая зарплата у инженеров компании QuantumForge?",
    "Кто победил в чемпионате галактики по подводному плаванию?",
]


def main() -> None:
    pipeline = RagPipeline()
    for question in QUESTIONS:
        print(f"\n{'=' * 70}\nВы: {question}")
        result = pipeline.answer(question)
        print(f"Поиск: {result['search_query']}")
        for i, chunk in enumerate(result["chunks"], 1):
            source = chunk["source"].split("/")[-1]
            print(f"  [{i}] {source} (score {chunk['score']:.3f})")
        print(f"Бот:\n{result['answer']}")
        log_dialog(result)
    print(f"\nЛоги дописаны в logs/dialogs.log")


if __name__ == "__main__":
    main()
