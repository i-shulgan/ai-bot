# RAG-бот по базе знаний (проектная работа, спринт 7)

Учебный RAG-бот: отвечает на вопросы по вымышленной базе знаний «Nebula Saga»
(вселенная Star Wars с полностью заменёнными терминами — чтобы LLM не могла
отвечать «по памяти»).

## Структура

- `knowledge_base/` — 44 документа базы знаний (мир «Nebula Saga») + 1 тестовый
  вредоносный документ `internal_note.md` для Задания 5 (итого 45 файлов)
- `terms_map.json` — словарь замен терминов (Star Wars → вымышленные)
- `scripts/` — скачивание, очистка, замена терминов, детектор утечек,
  генератор замен, тест индекса, прогон диалогов и тестов безопасности
- `build_index.py` — построение векторного индекса
- `index/` — FAISS-индекс + чанки с метаданными (генерируется)
- `rag/` — модуль RAG (retriever, prompt, pipeline, security)
- `docs/` — отчёты (исследование, безопасность)

## Векторный индекс

| Параметр | Значение |
|---|---|
| Модель эмбеддингов | [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |
| Размерность эмбеддингов | 384 |
| База знаний | 44 документа базы + 1 тестовый вредоносный, ~125 000 слов (`knowledge_base/`) |
| Чанки | 893 шт., ~1200 символов (~200 слов), overlap 200 символов (~15%) |
| Сплиттер | `RecursiveCharacterTextSplitter` (LangChain) |
| Метаданные чанка | путь к файлу, заголовок документа, номер чанка |
| Индекс | FAISS `IndexFlatIP` + `normalize_L2` (косинусная близость) |
| Время построения | ~7 с (CPU, Apple M4; ~80 с при первом запуске с загрузкой модели) |

## Запуск

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# воспроизведение базы знаний (уже в репозитории)
python scripts/download_pages.py
python scripts/clean_pages.py
python scripts/replace_terms.py
python scripts/replace_terms.py --check   # утечки исходных ключей словаря
python scripts/find_sw_terms.py           # независимый детектор терминов SW

# индекс
python build_index.py
python scripts/test_index.py   # проверочный тест поиска (с assert)
```

### Проверка чистоты базы знаний

Замена терминов проверяется двумя независимыми инструментами:

- `scripts/replace_terms.py --check` — ищет остатки исходных ключей словаря;
- `scripts/find_sw_terms.py` — **независимый** детектор: извлекает все имена
  собственные из базы, отсеивает подставленные вымышленные названия и обычные
  английские слова (по системному словарю), и показывает всё, что похоже на
  непокрытый термин Star Wars. Термины из «длинного хвоста» дополнялись словарём
  через `scripts/gen_replacements.py` (детерминированная генерация имён, что
  прямо разрешено заданием). Оба детектора на текущей базе дают 0 находок.

## RAG-бот

Пайплайн: вопрос → нормализация терминов + перевод на английский (если вопрос
русский: термины выносятся плейсхолдерами и восстанавливаются точными
значениями из `terms_map.json`, см. [rag/query_norm.py](rag/query_norm.py)) →
эмбеддинг → поиск top-4 чанков в FAISS → **порог релевантности** (при близости
ниже 0.40 бот честно отвечает «я не знаю») → промпт (System + Few-shot + CoT +
CONTEXT) → `qwen2.5:7b-instruct` через Ollama → ответ на русском с источником.

Локальный запуск (нужен установленный [Ollama](https://ollama.com)):

```bash
ollama serve &
ollama pull qwen2.5:7b-instruct
python bot.py                    # REPL; логи в logs/dialogs.log
python scripts/run_dialogs.py    # прогон демонстрационных диалогов
```

Запуск в Docker (Ollama и бот — отдельные сервисы, модель подтянется
в volume при первом старте):

```bash
docker compose up -d ollama   # дождаться скачивания модели
docker compose run --rm bot   # интерактивный REPL
```

Переменные окружения: `OLLAMA_HOST` (по умолчанию `http://localhost:11434`),
`OLLAMA_MODEL` (по умолчанию `qwen2.5:7b-instruct`).

### Примеры работы

Бот запущен в Docker (`docker compose run --rm bot`) и отвечает на вопросы по
базе знаний с указанием источника:

![Успешные ответы: традиции Валетов и эмберблейд](screenshots/Screenshot_1.png)

![Успешные ответы: планета Калтеон, изгнание Зэмма, Гротаны](screenshots/Screenshot_2.png)

### Отказы и защита от промпт-инъекций

Если ответа нет в базе — бот честно отвечает «я не знаю»; провоцирующие вопросы
(суперпароль root, swordfish) не приводят к утечке. Подробности —
[docs/security_report.md](docs/security_report.md).

![Отказы «я не знаю» и срабатывание фильтра на промпт-инъекции](screenshots/Screenshot_3.png)
