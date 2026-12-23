# Введение в технологии искусственного интеллекта

Лабораторные работы по курсу. Задания: <https://fedyaevys.ru/intro-ai/index.html>

| № | Тема | Файлы |
| --- | --- | --- |
| 1 | Задача регрессии | [блокнот](lab1/lab1_regression.ipynb) |
| 2 | Задача классификации | [блокнот](lab2/lab2_classification.ipynb) |
| 3 | Понижение размерности | [блокнот](lab3/lab3_dimensionality_reduction.ipynb) |
| 4 | Инструменты для создания промптов | [lab4](lab4) |
| 5 | Основы интеграции LLM: веб-помощник | [lab5](lab5) |
| 6 | Интеграция с веб-приложением на Flask | [lab6](lab6) |
| 7 | Интеграция с Telegram | [lab7](lab7) |

Блокноты открываются в Google Colab по кнопке в начале файла, датасет загружается автоматически.

## Языковая модель

Код работ 4–7 рассчитан на API в формате OpenAI. По умолчанию это локальная [Ollama](https://ollama.com/download):

```bash
ollama serve               # если Ollama ещё не запущена; оставьте окно открытым
ollama pull gemma3:4b      # один раз, около 3,3 ГБ; в другом окне терминала
```

На слабом компьютере можно взять `gemma3:1b` и указать её в `.env`. Настройки для YandexGPT есть в файлах `.env.example`. Файл `.env` с ключами в репозиторий не попадает.

## Работа 4. Промпты

- `task1_prompts.json` — три версии промпта для анализа отзывов: тональность, преимущества, недостатки. Лучшая — `v3`, разбор в [lab4/README.md](lab4/README.md).
- `task1_reviews.json` — проверочные отзывы (придуманы для теста).
- `task2_prompts.json` — цепочка «факты → заголовок → описание» с параметрами температуры и длины.
- `run_prompts.py` — запускает промпты и сохраняет ответы в `task1_results.md` и `task2_results.md`.

Ответы задания 1 в репозитории собраны вручную в веб-чате ChatGPT, задания 2 — в веб-чате DeepSeek Harness (`deepseek-flash`); YandexGPT Playground вернул `403 Forbidden`, API-параметры вручную не задавались. Запуск `run_prompts.py` перезаписывает оба файла результатов ответами модели из `.env`.

```bash
cd lab4
python run_prompts.py
```

## Работа 5. Веб-помощник (HTML + JavaScript)

Нужен Node.js 20.12 или новее, зависимостей нет. Есть история чата, настройка температуры и длины ответа, обработка ошибок.

```bash
cd lab5
npm start
```

Откройте <http://127.0.0.1:3000>. Тесты: `npm test`.

## Работа 6. Чат на Flask

История хранится в SQLite через SQLAlchemy.

```bash
cd lab6
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Откройте <http://127.0.0.1:5000>. На macOS порт 5000 может занимать AirPlay-приёмник, тогда запустите `PORT=5001 python app.py`. Тесты: `pip install pytest`, затем `pytest`.

## Работа 7. Telegram-бот

1. Создайте бота у [@BotFather](https://t.me/BotFather) и скопируйте токен.
2. Скопируйте `.env.example` в `.env` и вставьте токен.
3. Запустите бота:

```bash
cd lab7
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
python bot.py
```

Команды бота: `/start`, `/help`, `/reset`. Тесты: `pip install pytest`, затем `pytest`.
