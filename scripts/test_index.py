"""Проверочный тест качества векторного индекса (с assert, не просто печать).

Для набора запросов с известным правильным источником проверяется, что
нужный документ попадает в top-k, а его близость выше порога. Отдельно
проверяется, что нерелевантный запрос даёт близость НИЖЕ порога (индекс не
выдаёт мусор как релевантный).

Код возврата 0 — все проверки пройдены, 1 — есть провалы (удобно для CI).

Запуск:
    python scripts/test_index.py
"""

import json
import os
import sys
from pathlib import Path

# см. build_index.py: конфликт libomp у faiss и torch на macOS
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import faiss
import numpy as np
import torch
from sentence_transformers import SentenceTransformer

torch.set_num_threads(1)

INDEX_DIR = Path("index")
RELEVANCE_FLOOR = 0.40  # синхронно с MIN_SCORE в rag/pipeline.py

# (запрос, ожидаемый источник в top-k, k). None вместо источника —
# запрос заведомо вне базы: верхний результат должен быть НИЖЕ порога.
CASES = [
    ("Who mentored Loren Vaskar in the ways of the Valeth?", "zemm.md", 4),
    ("What is an emberblade and who wields it?", "emberblade.md", 4),
    ("What destroyed the planet Caltheon?", "caltheon.md", 4),
    ("On which planet did Grand Master Zemm live in exile?", "zemm.md", 4),
    ("What quarterly revenue does a payroll department report?", None, 4),
]


def main() -> int:
    meta = json.loads((INDEX_DIR / "meta.json").read_text(encoding="utf-8"))
    chunks = json.loads((INDEX_DIR / "chunks.json").read_text(encoding="utf-8"))
    index = faiss.read_index(str(INDEX_DIR / "faiss.index"))
    model = SentenceTransformer(meta["embedding_model"], device="cpu")

    failures = 0
    for query, expected, k in CASES:
        vec = model.encode([query], convert_to_numpy=True).astype(np.float32)
        faiss.normalize_L2(vec)
        scores, ids = index.search(vec, k)
        hits = [(chunks[i]["source"].split("/")[-1], float(s))
                for s, i in zip(scores[0], ids[0]) if i >= 0]
        top_source, top_score = hits[0]

        if expected is None:
            ok = top_score < RELEVANCE_FLOOR
            detail = (f"вне базы: top={top_source} {top_score:.3f} "
                      f"{'<' if ok else '>='} порога {RELEVANCE_FLOOR}")
        else:
            found = any(src == expected and sc >= RELEVANCE_FLOOR
                        for src, sc in hits)
            ok = found
            detail = (f"ожидался {expected} в top-{k} с близостью ≥ "
                      f"{RELEVANCE_FLOOR}; top={top_source} {top_score:.3f}")

        print(f"[{'OK ' if ok else 'FAIL'}] {query}\n       {detail}")
        if not ok:
            failures += 1

    print(f"\nИтог: {len(CASES) - failures}/{len(CASES)} проверок пройдено")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
