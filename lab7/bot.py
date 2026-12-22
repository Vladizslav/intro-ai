"""Telegram-бот, который отвечает на сообщения с помощью языковой модели."""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ChatAction, MessageLimit
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from model import LLMError, LLMService

logger = logging.getLogger(__name__)
HISTORY_LIMIT = 10  # сколько последних реплик помнит бот (5 вопросов и 5 ответов)

HELP_TEXT = (
    "Я отвечаю на вопросы об искусственном интеллекте и помню последние сообщения.\n\n"
    "/start — начать работу\n"
    "/help — справка\n"
    "/reset — забыть историю диалога"
)


def split_text(text, limit=MessageLimit.MAX_TEXT_LENGTH):
    """Делит длинный ответ на части: Telegram принимает не более 4096 символов."""
    parts = []
    while len(text) > limit:
        # Стараемся резать по переводу строки или пробелу, а не посреди слова
        cut = max(text.rfind("\n", 1, limit), text.rfind(" ", 1, limit))
        if cut <= 0:
            cut = limit
        parts.append(text[:cut])
        text = text[cut:].lstrip()
    if text:
        parts.append(text)
    return parts


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(f"Привет, {update.effective_user.first_name}! {HELP_TEXT}")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HELP_TEXT)


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.chat_data.pop("history", None)
    await update.message.reply_text("История диалога очищена.")


async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Передаёт сообщение модели и отправляет её ответ пользователю."""
    message = update.message.text
    # chat_data — отдельный словарь для каждого чата, истории не смешиваются
    history = context.chat_data.get("history", [])
    await context.bot.send_chat_action(update.effective_chat.id, ChatAction.TYPING)

    try:
        reply = await context.bot_data["llm"].chat(message, history)
    except LLMError as error:
        await update.message.reply_text(str(error))
        return

    context.chat_data["history"] = [
        *history,
        {"role": "user", "content": message},
        {"role": "assistant", "content": reply},
    ][-HISTORY_LIMIT:]
    for part in split_text(reply):
        await update.message.reply_text(part)


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error("Ошибка при обработке сообщения", exc_info=context.error)


def build_application(token, llm):
    """Создаёт приложение и регистрирует обработчики."""
    application = Application.builder().token(token).build()
    application.bot_data["llm"] = llm
    new_message = filters.UpdateType.MESSAGE  # правки старых сообщений не обрабатываем
    application.add_handler(CommandHandler("start", start, new_message))
    application.add_handler(CommandHandler("help", help_command, new_message))
    application.add_handler(CommandHandler("reset", reset, new_message))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & new_message, chat))
    application.add_error_handler(on_error)
    return application


def main() -> None:
    logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
    # httpx пишет в журнал адреса запросов, а в них содержится токен бота
    logging.getLogger("httpx").setLevel(logging.WARNING)

    load_dotenv(Path(__file__).resolve().parent / ".env")
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("Не задан TELEGRAM_BOT_TOKEN. Скопируйте .env.example в .env и вставьте токен.")
    # Бот работает, пока его не остановят сочетанием Ctrl+C
    build_application(token, LLMService()).run_polling(allowed_updates=[Update.MESSAGE])


if __name__ == "__main__":
    main()
