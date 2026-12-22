"""Тесты приложения. Языковая модель заменена заглушкой: pytest"""

import httpx
import openai
import pytest

from app import BASE_DIR, create_app
from models import ChatHistory, LLMError, LLMService


class FakeLLM:
    def __init__(self):
        self.error = None
        self.context = None

    def chat(self, message, history=()):
        self.context = [entry.user_message for entry in history]
        if self.error:
            raise LLMError(self.error)
        return f"Ответ на: {message}"


@pytest.fixture
def llm():
    return FakeLLM()


@pytest.fixture
def client(llm, tmp_path):
    return create_app(llm, f"sqlite:///{tmp_path}/test.db").test_client()


def test_reply_is_saved_and_shown(client):
    response = client.post("/chat", json={"message": " Привет "})
    assert response.status_code == 200
    assert response.json == {"reply": "Ответ на: Привет"}
    page = client.get("/").text
    assert "Ответ на: Привет" in page


def test_only_recent_messages_go_to_context(client, llm):
    for i in range(8):
        client.post("/chat", json={"message": str(i)})
    assert llm.context == ["2", "3", "4", "5", "6"]


@pytest.mark.parametrize("body", [None, {}, [], {"message": "  "}, {"message": 5}, {"message": "я" * 4001}])
def test_bad_request(client, body):
    assert client.post("/chat", json=body).status_code == 400


def test_llm_error_is_not_saved(client, llm):
    llm.error = "Модель недоступна"
    response = client.post("/chat", json={"message": "Привет"})
    assert response.status_code == 502
    assert response.json["error"] == "Модель недоступна"
    with client.application.app_context():
        assert ChatHistory.query.count() == 0


def test_html_is_escaped(client):
    client.post("/chat", json={"message": "<script>alert(1)</script>"})
    assert "<script>alert(1)" not in client.get("/").text


def test_clear(client):
    client.post("/chat", json={"message": "Привет"})
    assert client.post("/clear").status_code == 204
    assert "Привет" not in client.get("/").text


def make_service(handler):
    service = LLMService(BASE_DIR / "prompts" / "system.txt")
    service.client = openai.OpenAI(
        base_url="http://llm.test/v1", api_key="x", max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    return service


def test_service_sends_system_prompt_and_history():
    import json
    seen = {}

    def handler(request):
        seen.update(json.loads(request.content))
        return httpx.Response(200, json={
            "id": "1", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": " Да "}}],
        })

    history = [ChatHistory(user_message="раз", llm_reply="два")]
    assert make_service(handler).chat("три", history) == "Да"
    assert [m["role"] for m in seen["messages"]] == ["system", "user", "assistant", "user"]


@pytest.mark.parametrize("status, text", [(404, "не найдена"), (401, "ключ"), (500, "на стороне")])
def test_service_http_errors(status, text):
    with pytest.raises(LLMError, match=text):
        make_service(lambda request: httpx.Response(status, json={})).chat("x")


def test_service_connection_error():
    def handler(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(LLMError, match="недоступна"):
        make_service(handler).chat("x")
