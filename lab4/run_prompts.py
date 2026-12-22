"""Запускает промпты из JSON-файлов и сохраняет ответы модели в Markdown.

Работает с любым API в формате OpenAI. По умолчанию это локальная Ollama;
для YandexGPT или ChatGPT задайте LLM_BASE_URL, LLM_API_KEY и LLM_MODEL.
Сторонние библиотеки не нужны: python run_prompts.py
"""

import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def load_env(path):
    """Читает .env (KEY=VALUE), не переопределяя уже заданные переменные."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_env(BASE_DIR / ".env")

BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
API_KEY = os.getenv("LLM_API_KEY", "ollama")
MODEL = os.getenv("LLM_MODEL", "gemma3:4b")


def load(name):
    return json.loads((BASE_DIR / name).read_text(encoding="utf-8"))


def fill(template, values):
    """Подставляет {имя} за один проход, не трогая остальные фигурные скобки."""
    return re.sub(r"\{(\w+)\}", lambda m: values.get(m[1], m[0]), template)


def ask(prompt, values):
    """Отправляет модели системный и пользовательский промпт, возвращает ответ."""
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": prompt["system"]},
            {"role": "user", "content": fill(prompt["user"], values)},
        ],
        **prompt["parameters"],
    }
    request = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {API_KEY}"},
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        return json.load(response)["choices"][0]["message"]["content"].strip()


def parse_json(text):
    """Достаёт JSON из ответа, даже если модель обернула его в ```json."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        return json.loads(match[0]) if match else None
    except json.JSONDecodeError:
        return None


def run_task1():
    versions = load("task1_prompts.json")["versions"]
    reviews = load("task1_reviews.json")
    lines = ["# Задание 1. Анализ отзывов", "", f"Модель: `{MODEL}`", ""]
    score = {}
    for name, prompt in versions.items():
        lines += [f"## {name}. {prompt['purpose']}", ""]
        correct = 0
        for review in reviews:
            answer = ask(prompt, {"review": review["text"]})
            data = parse_json(answer)
            sentiment = data.get("sentiment") if data else None
            ok = sentiment == review["expected_sentiment"]
            correct += ok
            lines += [
                f"**{review['note']}.** {review['text']}", "",
                f"Ожидалось `{review['expected_sentiment']}`, получено `{sentiment}` — {'верно' if ok else 'неверно'}", "",
                "```json", json.dumps(data, ensure_ascii=False, indent=2) if data else answer, "```", "",
            ]
        score[name] = correct
    lines += ["## Итог", "", "| Версия | Верно определена тональность |", "| --- | --- |"]
    lines += [f"| {name} | {score[name]} из {len(reviews)} |" for name in versions]
    return "\n".join(lines) + "\n"


def run_task2():
    task = load("task2_prompts.json")
    values = {"sample_text": task["sample_text"]}
    lines = ["# Задание 2. Маркетинговое описание", "", f"Модель: `{MODEL}`", "",
             "## Образец текста", "", task["sample_text"], ""]
    for step in task["steps"]:
        # Ответ каждого шага становится входными данными для следующих
        values[step["id"]] = ask(step, values)
        p = step["parameters"]
        lines += [
            f"## {step['title']}", "",
            f"Температура: {p['temperature']}, максимальная длина: {p['max_tokens']} токенов. {step['why']}", "",
            "Промпт:", "", "```text", step["system"], "", step["user"], "```", "",
            "Ответ модели:", "", values[step["id"]], "",
        ]
    lines += ["## Готовый текст", "", f"**{values['headline']}**", "", values["description"], ""]
    return "\n".join(lines)


def main():
    for name, run in (("task1_results.md", run_task1), ("task2_results.md", run_task2)):
        try:
            result = run()
        except urllib.error.HTTPError as error:
            sys.exit(f"API вернул ошибку {error.code}: {error.read().decode(errors='replace')[:300]}")
        except OSError as error:
            sys.exit(f"Модель недоступна по адресу {BASE_URL}: {error}")
        (BASE_DIR / name).write_text(result, encoding="utf-8")
        print("Сохранено:", name)


if __name__ == "__main__":
    main()
