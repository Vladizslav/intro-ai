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

Код работ 5–7 рассчитан на API в формате OpenAI. По умолчанию это локальная [Ollama](https://ollama.com/download):

```bash
ollama serve               # если Ollama ещё не запущена; оставьте окно открытым
ollama pull gemma3:4b      # один раз, около 3,3 ГБ; в другом окне терминала
```

На слабом компьютере можно взять `gemma3:1b` и указать её в `.env`. Настройки для YandexGPT есть в файлах `.env.example`. Файл `.env` с ключами в репозиторий не попадает.

## Работа 4. Промпты

- `task1_prompts.json` — промпты для анализа отзывов (ChatGPT): три версии, лучшая — `v3`.
- `task2_results.md` — результаты цепочки «факты → заголовок → описание»: ответы DeepSeek Harness в веб-чате (YandexGPT Playground вернул `403 Forbidden`).

## Работа 5. Веб-помощник (HTML + JavaScript)

Нужен Node.js 20.12 или новее, зависимостей нет. Есть история чата, настройка температуры и длины ответа, обработка ошибок.

![Интерфейс lab5](lab5/screenshot.png)

Демонстрация интерфейса. Ответы ассистента на скриншоте — mock: Ollama во время съёмки была недоступна.

```bash
cd lab5
npm start
```

Откройте <http://127.0.0.1:3000>. Тесты: `npm test`.

## Работа 6. Чат на Flask

История хранится в SQLite через SQLAlchemy.

![Интерфейс lab6](lab6/screenshot.png)

Демонстрация интерфейса. Ответы ассистента на скриншоте — mock: Ollama во время съёмки была недоступна.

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
