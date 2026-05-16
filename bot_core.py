"""Сборка ответа: намерение → датасет диалогов → заглушка + сценарий рекламы."""

from __future__ import annotations

import random
from typing import Any, Dict, List, Optional, Tuple

from aviasales_client import search_offers_for_session
from bot_reply import BotReply
from config import BOT_CONFIG
from conversation import (
    _missing_step,
    booking_ready,
    build_natural_reply,
    gentle_fallback,
    is_vacation_wish,
    maybe_purchase_cta,
)
from dialogues import generate_answer_from_dialogues
from intent_engine import classify_intent
from nlp_utils import sentiment_score
from scenario import BotStats, SessionState, maybe_soft_pitch

_BOOKING_INTENTS = frozenset({"search_flight", "travel_wish", "booking_details"})


def _natural_booking_answer(replica: str, session: SessionState) -> BotReply:
    base = BotReply.plain(build_natural_reply(session, replica))
    if booking_ready(session) and _missing_step(session) is None:
        offers = search_offers_for_session(session)
        if offers:
            # Короткое подтверждение + отдельное сообщение со всеми вариантами
            intro = base.text.rstrip()
            if intro:
                intro += "\n\n"
            intro += "✈️ Нашёл варианты — смотрите ниже 👇"
            base = BotReply.plain(intro)
            base.follow_up = offers
        cta = maybe_purchase_cta(session)
        if cta and not base.follow_up:
            base = BotReply(
                text=f"{base.text.rstrip()}\n\n{cta}",
                parse_mode=base.parse_mode,
                buttons=list(base.buttons),
            )
    return base


def get_answer_by_intent(
    intent: str, replica: str, session: SessionState
) -> Optional[BotReply]:
    data = BOT_CONFIG["intents"].get(intent)
    if not data:
        return None

    if intent in _BOOKING_INTENTS and replica.strip():
        return _natural_booking_answer(replica, session)

    responses = data.get("responses") or []
    if not responses:
        return None
    return BotReply.plain(random.choice(responses))


def _append_pitch(reply: BotReply, pitch: Optional[str], stats: BotStats) -> BotReply:
    if not pitch:
        return reply
    stats.ad_inject += 1
    return BotReply(
        text=f"{reply.text.rstrip()}\n\n{pitch}",
        parse_mode=reply.parse_mode,
        buttons=list(reply.buttons),
    )


def bot_turn(
    replica: str,
    hist_theme: List[str],
    session: SessionState,
    vectorizer: Any,
    clf: Any,
    dialogues_structured: Dict[str, List],
    stats: BotStats,
) -> Tuple[BotReply, List[str]]:
    """Один шаг диалога. Возвращает (ответ, обновлённая история тем)."""
    session.tick()
    sentiment = sentiment_score(replica)
    intent, hist_theme = classify_intent(replica, hist_theme, vectorizer, clf)

    if intent is None and is_vacation_wish(replica):
        intent = "travel_wish"
        gen = BOT_CONFIG["intents"]["travel_wish"].get("theme_gen")
        if gen and gen not in hist_theme:
            hist_theme = [gen] + list(hist_theme)

    pitch = maybe_soft_pitch(session, sentiment)
    if booking_ready(session) and _missing_step(session) is None:
        pitch = None

    if intent:
        answer = get_answer_by_intent(intent, replica, session)
        if answer:
            stats.intent += 1
            if intent in ("hello", "bye") or pitch is None:
                return answer, hist_theme
            return _append_pitch(answer, pitch, stats), hist_theme

    if session.trip_goal or session.pending_route or session.pending_departure:
        stats.intent += 1
        answer = _natural_booking_answer(replica, session)
        if pitch is None or (booking_ready(session) and _missing_step(session) is None):
            return answer, hist_theme
        return _append_pitch(answer, pitch, stats), hist_theme

    gen = generate_answer_from_dialogues(replica, dialogues_structured)
    if gen:
        stats.generate += 1
        return _append_pitch(BotReply.plain(gen), pitch, stats), hist_theme

    stats.failure += 1
    return BotReply.plain(gentle_fallback(session)), hist_theme
