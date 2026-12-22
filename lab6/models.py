"""Модель (M в шаблоне MVC): таблица истории чата и сервис языковой модели."""

import logging
import os
from pathlib import Path

import openai
from flask_sqlalchemy import SQLAlchemy

logger = logging.getLogger(__name__)
db = SQLAlchemy()


class ChatHistory(db.Model):
    """Одна пара «вопрос пользователя — ответ модели»."""

    id = db.Column(db.Integer, primary_key=True)
    user_message = db.Column(db.Text, nullable=False)
    llm_reply = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, server_default=db.func.now())


class LLMError(Exception):
    """Ошибка обращения к модели с текстом, понятным пользователю."""


class LLMService:
    """Клиент языковой модели.

    Ollama и YandexGPT поддерживают формат OpenAI API, поэтому для смены
    модели достаточно изменить адрес, ключ и имя модели в файле .env.
    """

    def __init__(self, prompt_file):
        self.system_prompt = Path(prompt_file).read_text(encoding="utf-8").strip()
        self.model = os.getenv("LLM_MODEL", "gemma3:4b")
        self.client = openai.OpenAI(
            base_url=os.getenv("LLM_BASE_URL", "http://localhost:11434/v1"),
            api_key=os.getenv("LLM_API_KEY", "ollama"),
            timeout=120,
            max_retries=1,
        )

    def chat(self, message, history=()):
        """Отправляет вопрос вместе с прошлыми репликами и возвращает ответ.

        history — записи ChatHistory от старых к новым. Модель не помнит
        предыдущие запросы, поэтому контекст передаётся каждый раз.
        """
        messages = [{"role": "system", "content": self.system_prompt}]
        for entry in history:
            messages.append({"role": "user", "content": entry.user_message})
            messages.append({"role": "assistant", "content": entry.llm_reply})
        messages.append({"role": "user", "content": message})

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.7,  # креативность ответа
                max_tokens=1024,  # максимальная длина ответа
            )
        # Подробности пишем в журнал, пользователю показываем понятный текст.
        # APITimeoutError — частный случай APIConnectionError, поэтому он первый.
        except openai.APITimeoutError as error:
            logger.error("Таймаут LLM: %s", error)
            raise LLMError("Модель не ответила вовремя. Попробуйте ещё раз.") from error
        except openai.APIConnectionError as error:
            logger.error("Нет связи с LLM: %s", error)
            raise LLMError("Языковая модель недоступна. Проверьте, что Ollama запущена.") from error
        except openai.NotFoundError as error:
            logger.error("Модель не найдена: %s", error)
            raise LLMError(f"Модель «{self.model}» не найдена.") from error
        except (openai.AuthenticationError, openai.PermissionDeniedError) as error:
            logger.error("Нет доступа к LLM: %s", error)
            raise LLMError("Нет доступа к API. Проверьте ключ в файле .env.") from error
        except openai.OpenAIError as error:
            logger.error("Ошибка LLM: %s", error)
            raise LLMError("Ошибка на стороне языковой модели.") from error

        reply = (response.choices[0].message.content or "").strip() if response.choices else ""
        if not reply:
            raise LLMError("Модель вернула пустой ответ.")
        return reply
