"""Работа с языковой моделью: настройки, системный промпт, запрос к API."""

import logging
import os
from pathlib import Path

import openai

logger = logging.getLogger(__name__)
PROMPT_FILE = Path(__file__).resolve().parent / "prompts" / "system.txt"


class LLMError(Exception):
    """Ошибка обращения к модели с текстом, понятным пользователю."""


class LLMService:
    """Клиент языковой модели (Ollama, YandexGPT или другой API в формате OpenAI)."""

    def __init__(self):
        self.system_prompt = PROMPT_FILE.read_text(encoding="utf-8").strip()
        self.model = os.getenv("AI_MODEL", "gemma3:4b")
        # Асинхронный клиент: пока модель думает, бот отвечает другим пользователям
        self.client = openai.AsyncOpenAI(
            base_url=os.getenv("AI_BASE_URL", "http://localhost:11434/v1"),
            api_key=os.getenv("AI_API_KEY", "ollama"),
            timeout=120,
            max_retries=1,
        )

    async def chat(self, message, history=()):
        """Возвращает ответ на message с учётом history (список сообщений)."""
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    *history,
                    {"role": "user", "content": message},
                ],
                temperature=0.5,  # креативность ответа
                max_tokens=700,  # максимальная длина ответа
            )
        except openai.APITimeoutError as error:
            logger.error("Таймаут LLM: %s", error)
            raise LLMError("Модель не ответила вовремя. Попробуйте ещё раз.") from error
        except openai.APIConnectionError as error:
            logger.error("Нет связи с LLM: %s", error)
            raise LLMError("Языковая модель сейчас недоступна. Попробуйте позже.") from error
        except openai.OpenAIError as error:
            logger.error("Ошибка LLM: %s", error)
            raise LLMError("Не удалось получить ответ от модели.") from error

        reply = (response.choices[0].message.content or "").strip() if response.choices else ""
        if not reply:
            raise LLMError("Модель вернула пустой ответ.")
        return reply
