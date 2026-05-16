"""Локальная консоль (python main.py console) или Telegram (python main.py при заданном TELEGRAM_BOT_TOKEN)."""

from __future__ import annotations

import os
import sys

from dotenv import load_dotenv

from bot_core import bot_turn
from dialogues import load_structured_dialogues
from intent_engine import load_or_train
from scenario import BotStats, SessionState


def console_main() -> None:
    vec, clf = load_or_train()
    dlg = load_structured_dialogues()
    hist: list[str] = []
    session = SessionState()
    stats = BotStats()
    print("Режим консоли. Пустая строка — выход.")
    while True:
        try:
            line = input("> ").strip()
        except EOFError:
            break
        if not line:
            break
        reply, hist = bot_turn(line, hist, session, vec, clf, dlg, stats)
        r = reply
        while r:
            print("<", r.text[:500])
            for btn in r.buttons:
                print(f"   [кнопка] {btn.label}")
            r = r.follow_up
    print("stats:", stats)


if __name__ == "__main__":
    load_dotenv()
    if len(sys.argv) > 1 and sys.argv[1] == "console":
        console_main()
    elif os.environ.get("TELEGRAM_BOT_TOKEN"):
        from telegram_bot import main as tg_main

        tg_main()
    else:
        print("TELEGRAM_BOT_TOKEN не задан — интерактивная консоль. Для бота скопируйте .env.example в .env.")
        console_main()
