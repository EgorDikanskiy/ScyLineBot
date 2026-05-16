"""Запуск в Telegram (python-telegram-bot v21+). Токен только из переменной окружения."""

from __future__ import annotations

import html
import logging
import os
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from telegram import (
    BotCommand,
    BotCommandScopeAllPrivateChats,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    MenuButtonCommands,
    Update,
)
from telegram.constants import ChatAction, ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters
from telegram.request import HTTPXRequest

from bot_core import bot_turn
from bot_reply import BotReply, TicketButton
from dialogues import load_structured_dialogues
from intent_engine import load_or_train
from scenario import BotStats, SessionState
from voice_extra import (
    guess_audio_format,
    synthesize_reply_wav,
    transcribe_audio_bytes,
    voice_input_ready,
    voice_missing_hint,
)

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

BOT_COMMANDS = [
    BotCommand("start", "🏠 Начать диалог"),
    BotCommand("reset", "🔄 Сбросить подбор"),
    BotCommand("help", "❓ Справка и примеры"),
    BotCommand("stats", "📊 Статистика бота"),
]


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    return float(raw)


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    return int(raw)


def _user_store(context: ContextTypes.DEFAULT_TYPE) -> Dict[str, Any]:
    if "store" not in context.user_data:
        context.user_data["store"] = {
            "hist_theme": [],
            "session": SessionState(),
            "stats": BotStats(),
        }
    return context.user_data["store"]


def _reset_store(context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("store", None)
    context.user_data["store"] = {
        "hist_theme": [],
        "session": SessionState(),
        "stats": BotStats(),
    }


def _build_keyboard(buttons: List[TicketButton]) -> Optional[InlineKeyboardMarkup]:
    if not buttons:
        return None
    site = [b for b in buttons if b.label.startswith("🌐")]
    tickets = [b for b in buttons if not b.label.startswith("🌐")]

    rows: List[List[InlineKeyboardButton]] = []
    for i in range(0, min(len(tickets), 6), 2):
        pair = tickets[i : i + 2]
        rows.append([InlineKeyboardButton(b.label, url=b.url) for b in pair])
    for b in site:
        rows.append([InlineKeyboardButton(b.label, url=b.url)])
    return InlineKeyboardMarkup(rows) if rows else None


def _parse_mode(reply: BotReply) -> Optional[str]:
    if reply.parse_mode == "HTML":
        return ParseMode.HTML
    if reply.parse_mode == "Markdown":
        return ParseMode.MARKDOWN
    return None


async def _send_reply(message, reply: BotReply) -> None:
    kwargs: dict = {}
    pm = _parse_mode(reply)
    if pm:
        kwargs["parse_mode"] = pm
    markup = _build_keyboard(reply.buttons)
    if markup:
        kwargs["reply_markup"] = markup
    await message.reply_text(reply.text, **kwargs)
    if reply.follow_up:
        await _send_reply(message, reply.follow_up)


async def _post_init(application: Application) -> None:
    """Меню команд в интерфейсе Telegram (кнопка «Меню»)."""
    await application.bot.set_my_commands(
        BOT_COMMANDS,
        scope=BotCommandScopeAllPrivateChats(),
    )
    await application.bot.set_chat_menu_button(menu_button=MenuButtonCommands())
    if voice_input_ready():
        logger.info("Голосовой ввод: включён")
    else:
        logger.warning("Голосовой ввод выключен. %s", voice_missing_hint())


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    _reset_store(context)
    text = (
        "👋 <b>SkyLine Bot</b> — помощник по авиабилетам\n\n"
        "Напишите, куда хотите лететь:\n"
        "• <i>хочу на море</i>\n"
        "• <i>хочу в горы</i>\n"
        "• <i>Москва — Сочи 15 июля</i>\n\n"
        "🎤 Можно <b>голосом</b> — удерживайте микрофон и скажите, куда летите.\n\n"
        "Команды — в меню слева от поля ввода 👇"
    )
    if update.message:
        await update.message.reply_text(text, parse_mode=ParseMode.HTML)


async def cmd_reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    _reset_store(context)
    if update.message:
        await update.message.reply_text(
            "🔄 Диалог сброшен.\nКуда хотите полететь?",
        )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(
            "❓ <b>Справка</b>\n\n"
            "<b>Команды</b> (меню слева от ввода):\n"
            "/start — начать заново\n"
            "/reset — сбросить текущий подбор\n"
            "/help — эта справка\n"
            "/stats — статистика ответов\n\n"
            "<b>Примеры фраз:</b>\n"
            "🌊 хочу на море\n"
            "🏔 хочу в горы\n"
            "✈️ Москва — Сочи 8 августа\n"
            "🎤 <b>Голосом:</b> удерживайте кнопку микрофона в Telegram\n"
            "   (голосовое или аудиофайл — бот распознает русскую речь)\n"
            "   Пример: «хочу на море из Москвы в июле»",
            parse_mode=ParseMode.HTML,
        )


async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    st = _user_store(context)["stats"]
    if update.message:
        await update.message.reply_text(
            f"📊 <b>Статистика</b>\n"
            f"• по намерениям: {st.intent}\n"
            f"• из диалогов: {st.generate}\n"
            f"• не понял: {st.failure}\n"
            f"• реклама: {st.ad_inject}",
            parse_mode=ParseMode.HTML,
        )


async def _process_user_text(
    message,
    context: ContextTypes.DEFAULT_TYPE,
    text: str,
    *,
    from_voice: bool = False,
) -> None:
    store = _user_store(context)
    vec, clf = context.bot_data["vectorizer"], context.bot_data["clf"]
    dlg = context.bot_data["dialogues"]

    reply, store["hist_theme"] = bot_turn(
        text,
        store["hist_theme"],
        store["session"],
        vec,
        clf,
        dlg,
        store["stats"],
    )
    if from_voice:
        await message.reply_text(
            f"🎤 <i>Распознано:</i> {html.escape(text)}",
            parse_mode=ParseMode.HTML,
        )
    await _send_reply(message, reply)
    logger.info("replica=%r hist=%s voice=%s", text, store["hist_theme"], from_voice)

    if from_voice and os.environ.get("ENABLE_VOICE_REPLY") == "1":
        import io

        plain = reply.text
        if reply.follow_up:
            plain = f"{plain}\n{reply.follow_up.text}"
        audio = synthesize_reply_wav(plain)
        if audio:
            await message.reply_audio(audio=io.BytesIO(audio), title="Ответ бота")


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return
    await _process_user_text(update.message, context, update.message.text)


async def on_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.voice:
        return
    await _handle_audio_message(update, context, fmt="ogg")


async def on_audio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.audio:
        return
    audio = update.message.audio
    fmt = guess_audio_format(audio.mime_type, audio.file_name)
    await _handle_audio_message(update, context, fmt=fmt)


async def _handle_audio_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    *,
    fmt: str,
) -> None:
    message = update.message
    if not message:
        return

    if not voice_input_ready():
        await message.reply_text(
            "🎤 Голосовой ввод не настроен на сервере.\n"
            f"{voice_missing_hint()}\n\n"
            "Пока пишите текстом.",
        )
        return

    await message.chat.send_action(ChatAction.TYPING)

    if message.voice:
        tg_file = await message.voice.get_file()
    elif message.audio:
        tg_file = await message.audio.get_file()
    else:
        return

    data = await tg_file.download_as_bytearray()
    text = transcribe_audio_bytes(bytes(data), fmt=fmt)
    if not text:
        await message.reply_text(
            "🎤 Не расслышал или не разобрал.\n"
            "Попробуйте ещё раз чётче или напишите текстом.",
        )
        return

    await _process_user_text(message, context, text, from_voice=True)


def build_application() -> Application:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("Задайте TELEGRAM_BOT_TOKEN в .env или окружении.")

    vectorizer, clf = load_or_train()
    dialogues_structured = load_structured_dialogues()

    http_timeout = _env_float("TELEGRAM_HTTP_TIMEOUT", 60.0)
    request = HTTPXRequest(
        connect_timeout=http_timeout,
        read_timeout=http_timeout,
        write_timeout=http_timeout,
        media_write_timeout=http_timeout,
        pool_timeout=_env_float("TELEGRAM_POOL_TIMEOUT", 15.0),
    )
    app = (
        Application.builder()
        .token(token)
        .request(request)
        .post_init(_post_init)
        .build()
    )
    app.bot_data["vectorizer"] = vectorizer
    app.bot_data["clf"] = clf
    app.bot_data["dialogues"] = dialogues_structured

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("reset", cmd_reset))
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(MessageHandler(filters.VOICE, on_voice))
    app.add_handler(MessageHandler(filters.AUDIO, on_audio))
    return app


def main() -> None:
    app = build_application()
    retries = _env_int("TELEGRAM_BOOTSTRAP_RETRIES", 15)
    app.run_polling(allowed_updates=Update.ALL_TYPES, bootstrap_retries=retries)


if __name__ == "__main__":
    main()
