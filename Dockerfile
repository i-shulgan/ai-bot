FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# модель эмбеддингов запекается в образ, чтобы контейнер стартовал офлайн
RUN python -c "from sentence_transformers import SentenceTransformer; \
    SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"

COPY rag/ rag/
COPY bot.py .
COPY terms_map.json .

# FAISS-индекс и логи монтируются volume'ами (см. docker-compose.yml)
CMD ["python", "bot.py"]
