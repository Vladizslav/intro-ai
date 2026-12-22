"""Тесты бота без доступа к Telegram и языковой модели: pytest"""

import asyncio
import datetime as dt
import json

import httpx
import openai
import pytest
from telegram import Chat, Message, MessageEntity, Update, User
from telegram.ext import ExtBot

from bot import build_application, split_text
from model import LLMError, LLMService


class FakeLLM:
    def __init__(self):
        self.calls = []
        self.error = None

    async def chat(self, message, history=()):
        self.calls.append((message, list(history)))
        if self.error:
            raise LLMError(self.error)
        return f"Ответ на: {message}"


def run_dialog(monkeypatch, llm, messages):
    """Прогоняет сообщения (id чата, текст) через настоящие обработчики бота."""
    sent = []

    async def fake_send(self, chat_id, text, **kwargs):
        sent.append((chat_id, text))

    async def fake_action(self, chat_id, action, **kwargs):
        return True

    monkeypatch.setattr(ExtBot, "send_message", fake_send)
    monkeypatch.setattr(ExtBot, "send_chat_action", fake_action)

    async def scenario():
        app = build_application("123:TEST", llm)
        app._initialized = True  # пропускаем initialize(): он обращается к серверу Telegram
        app.bot._bot_user = User(1, "Bot", True, username="test_bot")
        for i, (chat_id, text) in enumerate(messages):
            entities = [MessageEntity("bot_command", 0, len(text))] if text.startswith("/") else []
            message = Message(i, dt.datetime.now(dt.timezone.utc), Chat(chat_id, "private"),
                              from_user=User(chat_id, "Анна", False), text=text, entities=entities)
            message.set_bot(app.bot)
            await app.process_update(Update(i, message=message))

    asyncio.run(scenario())
    return sent


def test_commands(monkeypatch):
    sent = run_dialog(monkeypatch, FakeLLM(), [(7, "/start"), (7, "/help")])
    assert "Привет, Анна!" in sent[0][1]
    assert "/reset" in sent[1][1]


def test_history_is_kept_per_chat_and_reset(monkeypatch):
    llm = FakeLLM()
    sent = run_dialog(monkeypatch, llm, [(7, "раз"), (7, "два"), (8, "другой чат"), (7, "/reset"), (7, "три")])
    assert sent[0] == (7, "Ответ на: раз")
    assert [m["content"] for m in llm.calls[1][1]] == ["раз", "Ответ на: раз"]
    assert llm.calls[2][1] == []
    assert llm.calls[3] == ("три", [])


def test_history_is_limited(monkeypatch):
    llm = FakeLLM()
    run_dialog(monkeypatch, llm, [(7, str(i)) for i in range(9)])
    assert len(llm.calls[-1][1]) == 10


def test_llm_error_is_reported(monkeypatch):
    llm = FakeLLM()
    llm.error = "Модель недоступна"
    sent = run_dialog(monkeypatch, llm, [(7, "раз"), (7, "два")])
    assert sent == [(7, "Модель недоступна")] * 2
    assert llm.calls[1][1] == []


def test_split_text():
    text = "слово " * 2000
    parts = split_text(text)
    assert all(0 < len(p) <= 4096 for p in parts)
    assert "".join(parts).replace(" ", "") == text.replace(" ", "")
    assert split_text("я" * 5000) == ["я" * 4096, "я" * 904]
    assert split_text("привет") == ["привет"]


def ask(handler):
    service = LLMService()
    service.client = openai.AsyncOpenAI(
        base_url="http://llm.test/v1", api_key="x", max_retries=0,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    return asyncio.run(service.chat("вопрос", [{"role": "user", "content": "раньше"}]))


def test_model_request():
    seen = {}

    def handler(request):
        seen.update(json.loads(request.content))
        return httpx.Response(200, json={
            "id": "1", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": " Да "}}],
        })

    assert ask(handler) == "Да"
    assert [m["role"] for m in seen["messages"]] == ["system", "user", "user"]


def test_model_unavailable():
    def handler(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(LLMError, match="недоступна"):
        ask(handler)
