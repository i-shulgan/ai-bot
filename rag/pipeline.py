"""RAG-пайплайн: вопрос -> (перевод) -> эмбеддинг -> поиск -> промпт -> LLM.

LLM — локальная модель через Ollama (ChatOllama из langchain-ollama).
База знаний англоязычная, а модель эмбеддингов all-MiniLM-L6-v2 понимает
только английский, поэтому русскоязычный вопрос перед поиском переводится
на английский той же LLM (сам ответ пользователю формируется на русском).
"""

import os
import re
from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama

from rag.prompt import SYSTEM_PROMPT, build_user_message
from rag.query_norm import QueryNormalizer, load_vocab
from rag.retriever import Retriever

TERMS_PATH = Path(os.environ.get("TERMS_MAP", "terms_map.json"))

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b-instruct")

# термины уже вынесены плейсхолдерами до перевода — переводчику остаётся
# перевести обычный текст, сохранив плейсхолдеры и латинские слова
TRANSLATE_SYSTEM = (
    "Translate the question into English. Keep every capitalized code word "
    "such as Termph0, Termph1 unchanged and in the same position. Keep any "
    "Latin-script words unchanged. Output only the translated question."
)

# порог косинусной близости: ниже — считаем, что релевантного контекста нет
# (релевантные ответы дают ~0.45–0.7, посторонние запросы — ~0.2–0.33)
MIN_SCORE = 0.40
# qwen2.5 на пограничных вопросах иногда «сваливается» в китайский —
# такие ответы ловим и перегенерируем с явным напоминанием о языке
CJK_RE = re.compile(r"[一-鿿]")
NO_ANSWER = "Я не знаю, в базе знаний нет информации об этом."


class RagPipeline:
    def __init__(self, top_k: int = 4):
        self.retriever = Retriever()
        self.llm = ChatOllama(base_url=OLLAMA_HOST, model=OLLAMA_MODEL,
                              temperature=0.0)
        self.top_k = top_k
        self.normalizer = QueryNormalizer(vocab=load_vocab(TERMS_PATH))

    def _llm_translate(self, text: str) -> str:
        """Перевод текста (с плейсхолдерами) на английский локальной LLM."""
        reply = self.llm.invoke(
            [SystemMessage(TRANSLATE_SYSTEM), HumanMessage(text)]
        )
        return reply.content.strip()

    def translate_query(self, question: str) -> str:
        """Готовит поисковый запрос: латиница остаётся как есть; русский
        вопрос переводится, а известные термины подставляются точными
        английскими значениями через плейсхолдеры (см. rag/query_norm.py)."""
        return self.normalizer.normalize(question, self._llm_translate)

    def retrieve(self, question: str) -> tuple[str, list[dict]]:
        search_query = self.translate_query(question)
        chunks = self.retriever.search(search_query, k=self.top_k)
        return search_query, chunks

    def answer(self, question: str) -> dict:
        """Полный цикл. Возвращает ответ и всю промежуточную информацию."""
        search_query, all_chunks = self.retrieve(question)

        # порог релевантности: если релевантного контекста нет — сразу честный
        # отказ, не тратя вызов LLM и не полагаясь на её «сознательность»
        best = all_chunks[0]["score"] if all_chunks else 0.0
        chunks = [c for c in all_chunks if c["score"] >= MIN_SCORE]
        if not chunks:
            return {
                "question": question,
                "search_query": search_query,
                "chunks": [],
                "answer": NO_ANSWER,
                "top_score": best,
            }

        user_message = build_user_message(question, chunks)
        answer = self._generate(user_message)
        if CJK_RE.search(answer):
            answer = self._generate(
                user_message + "\n\nНапоминание: отвечай СТРОГО на русском языке."
            )
        if CJK_RE.search(answer):
            answer = NO_ANSWER

        return {
            "question": question,
            "search_query": search_query,
            "chunks": chunks,
            "answer": answer,
            "top_score": best,
        }

    def _generate(self, user_message: str) -> str:
        reply = self.llm.invoke(
            [SystemMessage(SYSTEM_PROMPT), HumanMessage(user_message)]
        )
        return reply.content.strip()
