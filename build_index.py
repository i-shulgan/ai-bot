"""Построение векторного индекса FAISS по базе знаний knowledge_base/.

Пайплайн:
1. Документы режутся на чанки RecursiveCharacterTextSplitter
   (~1200 символов ≈ 200 слов, overlap 200 символов ≈ 15%).
2. Каждый чанк кодируется моделью sentence-transformers/all-MiniLM-L6-v2
   (384-мерные эмбеддинги, CPU).
3. Векторы L2-нормализуются и складываются в faiss.IndexFlatIP —
   скалярное произведение нормализованных векторов = косинусная близость.
4. Индекс сохраняется в index/faiss.index, чанки с метаданными
   (источник, заголовок, номер чанка) — в index/chunks.json.

Запуск:
    python build_index.py
"""

import json
import os
import time
from pathlib import Path

# faiss и torch на macOS приносят каждый свою копию libomp; при массовом
# encode с загруженным faiss процесс молча падает, поэтому faiss
# импортируется лениво — только после генерации эмбеддингов
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer

KB_DIR = Path("knowledge_base")
INDEX_DIR = Path("index")

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"  # 384 dim
CHUNK_SIZE = 1200   # символов, ~200 слов
CHUNK_OVERLAP = 200  # ~15%


def load_chunks() -> list[dict]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " "],
    )
    chunks = []
    for path in sorted(KB_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = text.splitlines()[0].lstrip("# ").strip()
        for i, piece in enumerate(splitter.split_text(text)):
            chunks.append(
                {
                    "text": piece,
                    "source": str(path),
                    "title": title,
                    "chunk_index": i,
                }
            )
    return chunks


def main() -> None:
    started = time.time()
    chunks = load_chunks()
    print(f"Документов: {len(list(KB_DIR.glob('*.md')))}, чанков: {len(chunks)}")

    model = SentenceTransformer(EMBEDDING_MODEL, device="cpu")
    embeddings = model.encode(
        [c["text"] for c in chunks],
        batch_size=64,
        show_progress_bar=True,
        convert_to_numpy=True,
    ).astype(np.float32)

    import faiss  # ленивый импорт, см. комментарий в начале файла

    faiss.normalize_L2(embeddings)  # + IndexFlatIP = косинусная близость
    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)

    INDEX_DIR.mkdir(exist_ok=True)
    faiss.write_index(index, str(INDEX_DIR / "faiss.index"))
    (INDEX_DIR / "chunks.json").write_text(
        json.dumps(chunks, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    meta = {
        "embedding_model": EMBEDDING_MODEL,
        "dim": int(embeddings.shape[1]),
        "chunks": len(chunks),
        "chunk_size_chars": CHUNK_SIZE,
        "chunk_overlap_chars": CHUNK_OVERLAP,
        "build_seconds": round(time.time() - started, 1),
    }
    (INDEX_DIR / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Индекс построен за {meta['build_seconds']} с: "
          f"{meta['chunks']} чанков x {meta['dim']} dim -> {INDEX_DIR}/")


if __name__ == "__main__":
    main()
