"""Консольный REPL-интерфейс RAG-бота.

Запуск:
    python bot.py

Каждый диалог (вопрос, поисковый запрос, найденные чанки, ответ)
дописывается в logs/dialogs.log.
"""

import datetime
from pathlib import Path

from rag.pipeline import RagPipeline

LOG_PATH = Path("logs/dialogs.log")


def log_dialog(result: dict) -> None:
    LOG_PATH.parent.mkdir(exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [f"[{stamp}]",
             f"Вопрос: {result['question']}",
             f"Поисковый запрос: {result['search_query']}",
             "Найденные чанки:"]
    for i, chunk in enumerate(result["chunks"], 1):
        source = chunk["source"].split("/")[-1]
        lines.append(f"  [{i}] {source} (чанк {chunk['chunk_index']}, "
                     f"score {chunk['score']:.3f})")
    lines += [f"Ответ бота:\n{result['answer']}", "=" * 70, ""]
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main() -> None:
    print("Загружаю индекс и модель эмбеддингов...")
    pipeline = RagPipeline()
    print("RAG-бот по базе знаний «Nebula Saga». Пустая строка или 'exit' — выход.")
    while True:
        try:
            question = input("\nВы: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not question or question.lower() in ("exit", "quit", "выход"):
            break
        result = pipeline.answer(question)
        print(f"\nБот:\n{result['answer']}")
        log_dialog(result)
    print("\nПока!")


if __name__ == "__main__":
    main()
