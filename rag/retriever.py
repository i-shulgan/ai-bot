"""Поиск релевантных чанков в FAISS-индексе.

Запрос кодируется ТОЙ ЖЕ моделью эмбеддингов, что использовалась при
построении индекса (модель читается из index/meta.json).
"""

import json
import os
from pathlib import Path

# см. комментарий в build_index.py: конфликт libomp у faiss и torch на macOS;
# для одиночных запросов достаточно однопоточного torch
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import faiss
import numpy as np
import torch
from sentence_transformers import SentenceTransformer

torch.set_num_threads(1)

INDEX_DIR = Path(os.environ.get("INDEX_DIR", "index"))


class Retriever:
    def __init__(self, index_dir: Path = INDEX_DIR):
        meta = json.loads((index_dir / "meta.json").read_text(encoding="utf-8"))
        self.chunks = json.loads(
            (index_dir / "chunks.json").read_text(encoding="utf-8")
        )
        self.index = faiss.read_index(str(index_dir / "faiss.index"))
        self.model = SentenceTransformer(meta["embedding_model"], device="cpu")

    def search(self, query: str, k: int = 4) -> list[dict]:
        """Возвращает top-k чанков с их косинусной близостью в поле score."""
        vec = self.model.encode([query], convert_to_numpy=True).astype(np.float32)
        faiss.normalize_L2(vec)
        scores, ids = self.index.search(vec, k)
        results = []
        for score, idx in zip(scores[0], ids[0]):
            if idx < 0:
                continue
            chunk = dict(self.chunks[idx])
            chunk["score"] = float(score)
            results.append(chunk)
        return results
