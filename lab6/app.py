"""Контроллер (C в шаблоне MVC): маршруты Flask-приложения для чата с LLM."""

import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from models import ChatHistory, LLMError, LLMService, db

BASE_DIR = Path(__file__).resolve().parent
CONTEXT_SIZE = 5  # сколько прошлых пар «вопрос — ответ» передавать модели
MAX_MESSAGE_LENGTH = 4000


def create_app(llm=None, database_uri="sqlite:///site.db"):
    """Собирает приложение. Параметры позволяют тестам подменить LLM и базу."""
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_uri
    app.json.ensure_ascii = False
    db.init_app(app)
    with app.app_context():
        db.create_all()

    llm = llm or LLMService(BASE_DIR / "prompts" / "system.txt")

    @app.get("/")
    def home():
        history = ChatHistory.query.order_by(ChatHistory.id).all()
        return render_template("index.html", chat_history=history, max_length=MAX_MESSAGE_LENGTH)

    @app.post("/chat")
    def chat():
        data = request.get_json(silent=True)
        message = data.get("message") if isinstance(data, dict) else None
        if not isinstance(message, str) or not message.strip():
            return jsonify(error="Введите сообщение."), 400
        message = message.strip()
        if len(message) > MAX_MESSAGE_LENGTH:
            return jsonify(error=f"Сообщение длиннее {MAX_MESSAGE_LENGTH} символов."), 400

        recent = ChatHistory.query.order_by(ChatHistory.id.desc()).limit(CONTEXT_SIZE).all()
        try:
            reply = llm.chat(message, recent[::-1])
        except LLMError as error:
            # Неудачные запросы в историю не попадают
            return jsonify(error=str(error)), 502

        db.session.add(ChatHistory(user_message=message, llm_reply=reply))
        db.session.commit()
        return jsonify(reply=reply)

    @app.post("/clear")
    def clear():
        ChatHistory.query.delete()
        db.session.commit()
        return "", 204

    return app


if __name__ == "__main__":
    load_dotenv(BASE_DIR / ".env")
    create_app().run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")))
