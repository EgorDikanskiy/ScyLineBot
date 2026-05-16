"""Ответ бота: текст + опциональные кнопки для Telegram."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class TicketButton:
    label: str
    url: str


@dataclass
class BotReply:
    text: str
    parse_mode: Optional[str] = None
    buttons: List[TicketButton] = field(default_factory=list)
    follow_up: Optional["BotReply"] = None

    @staticmethod
    def plain(text: str) -> "BotReply":
        return BotReply(text=text)

    def merge(self, extra: "BotReply") -> "BotReply":
        """Склеить второй блок (например, результаты поиска)."""
        text = self.text.rstrip()
        if extra.text.strip():
            text = f"{text}\n\n{extra.text}" if text else extra.text
        return BotReply(
            text=text,
            parse_mode=extra.parse_mode or self.parse_mode,
            buttons=[*self.buttons, *extra.buttons],
        )
