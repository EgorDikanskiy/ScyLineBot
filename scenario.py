"""Ненавязчивый перевод диалога к рекламе (сценарий) и учёт статистики."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

from config import PRODUCTS


@dataclass
class SessionState:
    message_count: int = 0
    last_pitch_index: int = -1
    ad_step: int = 0  # после серии реплик предлагаем следующий товар
    pending_route: str = ""
    pending_country: str = ""
    pending_departure: str = ""
    pending_return: str = ""
    travel_class: str = ""  # эконом / бизнес
    trip_goal: str = ""  # «отдых у море», «отпуск» и т.п.
    pending_origin: str = ""
    pending_dest: str = ""

    def tick(self) -> None:
        self.message_count += 1

    def clear_booking(self) -> None:
        """Сброс слотов бронирования (после /reset или нового запроса)."""
        self.pending_route = ""
        self.pending_country = ""
        self.pending_departure = ""
        self.pending_return = ""
        self.travel_class = ""
        self.trip_goal = ""
        self.pending_origin = ""
        self.pending_dest = ""


@dataclass
class BotStats:
    intent: int = 0
    generate: int = 0
    failure: int = 0
    ad_inject: int = 0


def maybe_soft_pitch(state: SessionState, sentiment: float) -> Optional[str]:
    """
    Мягкая реклама в середине диалога (не в конце — там отдельный CTA о покупке).
    """
    if sentiment < -0.3:
        return None
    if state.message_count < 4:
        return None
    # когда уже готовы к покупке — не перебиваем
    if state.pending_departure and (state.pending_route or state.trip_goal):
        if state.message_count >= 5:
            return None
    if state.message_count % 5 != 0:
        return None

    idx = (state.last_pitch_index + 1) % len(PRODUCTS)
    product = PRODUCTS[idx]
    state.last_pitch_index = idx
    state.ad_step += 1
    opener = random.choice(
        [
            "Кстати, ",
            "Если коротко про наши предложения: ",
            "По популярным запросам сейчас часто берут: ",
        ]
    )
    return f"{opener}{product['title']}. {product['pitch']}"
