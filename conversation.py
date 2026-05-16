"""Естественные реплики: пошаговый диалог и предложение оформить билет."""

from __future__ import annotations

import random
import re
from typing import List, Optional

from booking_parse import extract_route_cities, extract_travel_date
from nlp_utils import clear_phrase
from scenario import SessionState

# Пожелания без конкретного города
_SEA_MARKERS = (
    "море",
    "морю",
    "пляж",
    "морск",
    "океан",
    "шезлонг",
    "загорать",
    "загорание",
    "тепл",
    "на юг",
    "юга",
    "all inclusive",
)

_MOUNTAIN_MARKERS = (
    "горы",
    "гору",
    "горный",
    "горнолыж",
    "лыж",
    "сноуборд",
    "катать",
    "каталк",
    "вершин",
    "альп",
    "эльбрус",
    "полян",
    "шерегеш",
    "домбай",
    "архыз",
    "роза хутор",
    "кавказ",
    "снег",
    "склон",
    "подъемник",
)

_COMMON_VACATION_MARKERS = (
    "отпуск",
    "отдых",
    "отдыха",
    "курорт",
    "каникулы",
)

_CITY_NAMES = {
    # Москва и СПб
    "москва": "Москва", "москвы": "Москва", "москву": "Москва",
    "петербург": "Санкт-Петербург", "санкт-петербург": "Санкт-Петербург",
    "питер": "Санкт-Петербург", "спб": "Санкт-Петербург",
    # Юг России
    "сочи": "Сочи", "анапа": "Анапа", "новороссийск": "Новороссийск",
    "краснодар": "Краснодар", "краснодара": "Краснодар",
    "ростов": "Ростов-на-Дону", "ростов-на-дону": "Ростов-на-Дону",
    "ставрополь": "Ставрополь", "ставрополя": "Ставрополь", "ставрополе": "Ставрополь",
    "минеральные воды": "Минеральные Воды", "минводы": "Минеральные Воды",
    "пятигорск": "Пятигорск", "кисловодск": "Кисловодск",
    "нальчик": "Нальчик", "махачкала": "Махачкала",
    "астрахань": "Астрахань", "волгоград": "Волгоград", "элиста": "Элиста",
    # Сибирь и Дальний Восток
    "новосибирск": "Новосибирск", "новосибирска": "Новосибирск",
    "красноярск": "Красноярск", "красноярска": "Красноярск",
    "омск": "Омск", "томск": "Томск", "барнаул": "Барнаул",
    "иркутск": "Иркутск", "улан-удэ": "Улан-Удэ", "чита": "Чита",
    "якутск": "Якутск", "магадан": "Магадан", "южно-сахалинск": "Южно-Сахалинск",
    "владивосток": "Владивосток", "хабаровск": "Хабаровск", "благовещенск": "Благовещенск",
    "петропавловск-камчатский": "Петропавловск-Камчатский",
    # Урал
    "екатеринбург": "Екатеринбург", "екатеринбурга": "Екатеринбург",
    "челябинск": "Челябинск", "пермь": "Пермь", "тюмень": "Тюмень",
    "уфа": "Уфа", "оренбург": "Оренбург", "магнитогорск": "Магнитогорск",
    "нижний тагил": "Нижний Тагил", "курган": "Курган",
    # Поволжье
    "казань": "Казань", "казани": "Казань",
    "самара": "Самара", "нижний новгород": "Нижний Новгород",
    "нижний": "Нижний Новгород",
    "саратов": "Саратов", "ульяновск": "Ульяновск",
    "пенза": "Пенза", "тольятти": "Тольятти", "чебоксары": "Чебоксары",
    "йошкар-ола": "Йошкар-Ола", "саранск": "Саранск",
    # Центр России
    "воронеж": "Воронеж", "воронежа": "Воронеж",
    "липецк": "Липецк", "тамбов": "Тамбов", "белгород": "Белгород",
    "курск": "Курск", "орёл": "Орёл", "орел": "Орёл",
    "тула": "Тула", "рязань": "Рязань", "брянск": "Брянск",
    "смоленск": "Смоленск", "калуга": "Калуга", "тверь": "Тверь",
    "ярославль": "Ярославль", "кострома": "Кострома",
    "иваново": "Иваново", "владимир": "Владимир",
    "нижний новгород": "Нижний Новгород",
    # Северо-Запад
    "мурманск": "Мурманск", "петрозаводск": "Петрозаводск",
    "архангельск": "Архангельск", "вологда": "Вологда",
    "сыктывкар": "Сыктывкар", "калининград": "Калининград",
    "псков": "Псков", "великий новгород": "Великий Новгород",
    "череповец": "Череповец",
    # Горнолыжные курорты
    "шерегеш": "Шерегеш", "домбай": "Домбай", "архыз": "Архыз",
    "поляна": "Красная Поляна", "красная поляна": "Красная Поляна",
    "роза хутор": "Роза Хутор",
    # Зарубеж — популярные направления
    "турция": "Турция", "анталья": "Анталья", "стамбул": "Стамбул",
    "египет": "Египет", "хургада": "Хургада", "шарм-эль-шейх": "Шарм-эль-Шейх",
    "оаэ": "ОАЭ", "дубай": "Дубай", "абу-даби": "Абу-Даби",
    "таиланд": "Таиланд", "бангкок": "Бангкок", "пхукет": "Пхукет",
    "япония": "Япония", "токио": "Токио", "osaka": "Осака", "осака": "Осака",
    "китай": "Китай", "пекин": "Пекин", "шанхай": "Шанхай",
    "франция": "Франция", "париж": "Париж",
    "германия": "Германия", "берлин": "Берлин", "мюнхен": "Мюнхен",
    "испания": "Испания", "барселона": "Барселона", "мадрид": "Мадрид",
    "италия": "Италия", "рим": "Рим", "милан": "Милан", "венеция": "Венеция",
    "греция": "Греция", "афины": "Афины", "крит": "Крит",
    "кипр": "Кипр", "лимассол": "Лимассол",
    "грузия": "Грузия", "тбилиси": "Тбилиси", "батуми": "Батуми",
    "армения": "Армения", "ереван": "Ереван",
    "азербайджан": "Азербайджан", "баку": "Баку",
    "казахстан": "Казахстан", "алматы": "Алматы", "астана": "Астана",
    "узбекистан": "Узбекистан", "ташкент": "Ташкент", "самарканд": "Самарканд",
    "беларусь": "Беларусь", "минск": "Минск",
    "великобритания": "Великобритания", "лондон": "Лондон",
    "нидерланды": "Нидерланды", "амстердам": "Амстердам",
    "чехия": "Чехия", "прага": "Прага",
    "австрия": "Австрия", "вена": "Вена",
    "швейцария": "Швейцария", "цюрих": "Цюрих", "женева": "Женева",
    "индия": "Индия", "гоа": "Гоа", "дели": "Дели", "мумбаи": "Мумбаи",
    "вьетнам": "Вьетнам", "ханой": "Ханой", "хошимин": "Хошимин",
    "мальдивы": "Мальдивы", "куба": "Куба", "гавана": "Гавана",
    "сша": "США", "нью-йорк": "Нью-Йорк", "лос-анджелес": "Лос-Анджелес",
    "майами": "Майами", "чикаго": "Чикаго",
    "канада": "Канада", "торонто": "Торонто", "ванкувер": "Ванкувер",
}

_SEA_DEST_KEYS = frozenset({"сочи", "анапа", "турция", "анталья", "египет", "хургада"})
_MOUNTAIN_DEST_KEYS = frozenset({"шерегеш", "домбай", "архыз", "поляна", "красная поляна", "сочи"})

_SKIP_CITY_REPLY = frozenset(
    {
        "да",
        "нет",
        "ок",
        "ага",
        "конечно",
        "подтверждаю",
        "эконом",
        "бизнес",
        "привет",
        "пока",
        "спасибо",
    }
)

_VAGUE_DEST_WORDS = frozenset(
    {
        "море",
        "морю",
        "пляж",
        "отпуск",
        "отдых",
        "гор",
        "горы",
        "гору",
        "горнолыж",
        "лыж",
        "курорт",
    }
)

_TRAVEL_VERBS = (
    "хочу",
    "хотел",
    "хотела",
    "мечтаю",
    "планирую",
    "собираюсь",
    "поеду",
    "поехать",
    "улететь",
    "улетать",
    "полететь",
    "лететь",
    "улетаю",
    "лечу",
    "летим",
    "нужен отдых",
    "устал",
)

def _has_travel_intent(t: str) -> bool:
    return (
        any(v in t for v in _TRAVEL_VERBS)
        or "на море" in t
        or "к морю" in t
        or "в горы" in t
        or "на горы" in t
        or "на лыж" in t
    )


def is_sea_wish(text: str) -> bool:
    t = clear_phrase(text)
    if not t:
        return False
    if "на море" in t or "к морю" in t or "на пляж" in t:
        return True
    has_sea = any(m in t for m in _SEA_MARKERS)
    has_common = any(m in t for m in _COMMON_VACATION_MARKERS)
    if has_sea and (_has_travel_intent(t) or len(t) < 55):
        return True
    if has_common and has_sea:
        return True
    return False


def is_mountain_wish(text: str) -> bool:
    t = clear_phrase(text)
    if not t:
        return False
    if any(p in t for p in ("в горы", "на горы", "в гору", "на горнолыж", "на лыж")):
        return True
    has_mount = any(m in t for m in _MOUNTAIN_MARKERS)
    if not has_mount:
        return False
    if _has_travel_intent(t) or len(t) < 60:
        return True
    if "горнолыж" in t or "сноуборд" in t:
        return True
    return False


def is_vacation_wish(text: str) -> bool:
    """Море, горы или общий отпуск без конкретного маршрута."""
    return is_sea_wish(text) or is_mountain_wish(text)


def _norm_city(token: str) -> str:
    key = token.lower().strip()
    return _CITY_NAMES.get(key, token.strip().title())


def _extract_single_city(text: str) -> Optional[str]:
    """Один город в короткой реплике («Ставрополь», «из Казани»)."""
    t = clear_phrase(text)
    if not t or len(t) > 48:
        return None
    if extract_travel_date(t) or is_vacation_wish(t):
        return None
    t = re.sub(r"^(?:из|от|в|на)\s+", "", t, flags=re.I).strip()
    if len(t.split()) > 4:
        return None
    if not re.fullmatch(r"[а-яёa-z\-\s]+", t, re.I):
        return None
    low = t.lower()
    if low in _VAGUE_DEST_WORDS or low in _SKIP_CITY_REPLY:
        return None
    if re.search(r"\d", t):
        return None
    if len(low) < 3:
        return None
    return _norm_city(t)


def _assign_city_slot(session: SessionState, city: str) -> None:
    if session.pending_route and session.pending_origin and session.pending_dest:
        return
    if not session.pending_origin:
        session.pending_origin = city
    elif not session.pending_dest and session.pending_origin.lower() != city.lower():
        session.pending_dest = city
    _sync_route(session)


def _sync_route(session: SessionState) -> None:
    """Собирает pending_route из origin/dest."""
    if session.pending_origin and session.pending_dest:
        session.pending_route = f"{session.pending_origin} — {session.pending_dest}"


def _trip_kind(goal: str) -> str:
    if "гор" in goal:
        return "mountain"
    if "море" in goal:
        return "sea"
    return "generic"


def apply_trip_hints(replica: str, session: SessionState) -> None:
    """Дополняет слоты из свободной речи (море, отпуск, города)."""
    t = clear_phrase(replica)
    if not t:
        return

    # Новое пожелание — сброс предыдущего незавершённого подбора
    if is_vacation_wish(t) and (
        session.pending_departure
        or session.pending_route
        or session.pending_origin
        or session.pending_dest
    ):
        session.clear_booking()

    if is_mountain_wish(t):
        session.trip_goal = "отдых в горах"
    elif is_sea_wish(t):
        session.trip_goal = "отдых у море"
    elif any(m in t for m in _COMMON_VACATION_MARKERS) and _has_travel_intent(t):
        session.trip_goal = session.trip_goal or "отпуск"

    route = extract_route_cities(t)
    if route:
        session.pending_origin = _norm_city(route[0])
        session.pending_dest = _norm_city(route[1])
        _sync_route(session)
        if "море" in route[1].lower() or route[1] in ("сочи", "анапа"):
            session.trip_goal = session.trip_goal or "отдых у море"

    # «из москвы», «вылет из петербурга»
    m_from = re.search(r"(?:из|от)\s+([а-яёa-z\- ]{3,})", t)
    if m_from and not session.pending_route:
        session.pending_origin = _norm_city(m_from.group(1).strip())

    m_to = re.search(r"(?:в|на)\s+([а-яё-]{3,})(?:\s|$)", t)
    if m_to and not session.pending_route:
        dest = m_to.group(1)
        if dest not in _VAGUE_DEST_WORDS:
            session.pending_dest = _norm_city(dest)

    kind = _trip_kind(session.trip_goal or "")
    for key in _SEA_DEST_KEYS | _MOUNTAIN_DEST_KEYS:
        if key in t:
            name = _CITY_NAMES[key]
            if kind == "mountain" and key in _MOUNTAIN_DEST_KEYS:
                session.pending_dest = name
            elif kind == "sea" and key in _SEA_DEST_KEYS:
                session.pending_dest = name
            elif kind == "generic":
                if key in _MOUNTAIN_DEST_KEYS:
                    session.pending_dest = name
                elif key in _SEA_DEST_KEYS:
                    session.pending_dest = name
            break

    in_booking = bool(
        session.trip_goal
        or session.pending_route
        or session.pending_origin
        or session.pending_dest
        or session.pending_departure
    )
    if in_booking:
        city = _extract_single_city(replica)
        if city:
            _assign_city_slot(session, city)

    d = extract_travel_date(t)
    if d:
        if re.search(r"обратн|возврат", t):
            session.pending_return = d
        elif session.pending_departure and session.pending_departure != d:
            session.pending_return = d
        else:
            session.pending_departure = d

    for key, country in (
        ("япон", "Япония"),
        ("кита", "Китай"),
        ("пекин", "Китай"),
        ("турц", "Турция"),
        ("дубай", "ОАЭ"),
        ("тайланд", "Таиланд"),
        ("египет", "Египет"),
    ):
        if key in t:
            session.pending_country = country

    if re.search(r"\bэконом", t):
        session.travel_class = "эконом"
    if re.search(r"\bбизнес", t):
        session.travel_class = "бизнес"
    if re.search(r"одну сторону|без обратн|только туда", t):
        session.pending_return = "не нужен"

    _sync_route(session)


def _has_return_decision(session: SessionState) -> bool:
    return bool(session.pending_return)


def _route_complete(session: SessionState) -> bool:
    if not session.pending_origin or not session.pending_dest:
        return False
    return session.pending_origin.lower() != session.pending_dest.lower()


def booking_ready(session: SessionState) -> bool:
    """Достаточно данных, чтобы показать цены и предложить покупку."""
    if not _route_complete(session):
        return False
    if not session.pending_departure:
        return False
    if _has_return_decision(session) or session.travel_class:
        return True
    return False


def _booking_active(session: SessionState) -> bool:
    return bool(
        session.trip_goal
        or session.pending_route
        or session.pending_origin
        or session.pending_dest
        or session.pending_departure
    )


def _missing_step(session: SessionState) -> Optional[str]:
    """Один следующий вопрос — не списком."""
    if not _booking_active(session):
        return None

    if not session.pending_origin:
        return "origin"

    if not session.pending_dest:
        kind = _trip_kind(session.trip_goal or "")
        if kind == "sea":
            return "sea_dest"
        if kind == "mountain":
            return "mountain_dest"
        return "dest"

    if not session.pending_departure:
        return "departure"

    if not _has_return_decision(session):
        return "return"

    if not session.travel_class:
        return "class"

    return None


def _step_question(step: str, session: SessionState) -> str:
    if step == "origin":
        return "Из какого города вылетаете?"
    if step == "sea_dest":
        return "Куда на море — Сочи, Турция, другой город?"
    if step == "mountain_dest":
        return "Куда в горы — Поляна, Шерегеш, другой курорт?"
    if step == "dest":
        return "Куда летите?"
    if step == "departure":
        return "Когда вылет? Например: 6 июля."
    if step == "return":
        return "Обратный билет нужен? Дата или «только туда»."
    if step == "class":
        return "Эконом или бизнес?"
    return ""


def _micro_ack(
    prev_origin: str,
    prev_dest: str,
    prev_dep: str,
    prev_return: str,
    prev_class: str,
    session: SessionState,
) -> str:
    if (
        not prev_origin
        and not prev_dest
        and session.pending_origin
        and session.pending_dest
    ):
        return f"Ок, {session.pending_origin} — {session.pending_dest}."
    if not prev_origin and session.pending_origin:
        return f"Ок, {session.pending_origin}."
    if not prev_dest and session.pending_dest:
        return f"Понял, {session.pending_dest}."
    if not prev_dep and session.pending_departure:
        return f"Хорошо, {session.pending_departure}."
    if not prev_return and session.pending_return == "не нужен":
        return "Ок, только туда."
    if not prev_return and session.pending_return:
        return f"Обратно {session.pending_return} — записал."
    if not prev_class and session.travel_class:
        return f"Ок, {session.travel_class}."
    return ""


def maybe_purchase_cta(session: SessionState) -> Optional[str]:
    if not booking_ready(session):
        return None
    return random.choice(
        [
            "Ниже варианты — можно оформить на Aviasales.",
            "Готово, смотрите цены по ссылкам. Если что — подскажу.",
        ]
    )


def build_natural_reply(session: SessionState, replica: str = "") -> str:
    """Короткий ответ: подтверждение + один вопрос."""
    prev_origin = session.pending_origin
    prev_dest = session.pending_dest
    prev_dep = session.pending_departure
    prev_return = session.pending_return
    prev_class = session.travel_class

    apply_trip_hints(replica, session)
    ack = _micro_ack(prev_origin, prev_dest, prev_dep, prev_return, prev_class, session)

    step = _missing_step(session)
    if step:
        if is_vacation_wish(replica) and session.message_count <= 2 and not ack:
            if is_mountain_wish(replica):
                lead = "Класс, в горы! "
            else:
                lead = "На море — отлично! "
            return (lead + _step_question(step, session)).strip()
        if ack:
            return f"{ack} {_step_question(step, session)}".strip()
        return _step_question(step, session)

    if booking_ready(session):
        return random.choice(
            [
                "Ок, понял. Сейчас подберу варианты билетов.",
                "Всё ясно — смотрю рейсы и цены.",
            ]
        )

    if ack:
        return ack
    return random.choice(
        [
            "Куда летим и когда примерно?",
            "Напишите откуда и куда — подберу билеты.",
        ]
    )


def gentle_fallback(session: SessionState) -> str:
    step = _missing_step(session)
    if step:
        return _step_question(step, session)
    return "Куда летим? Можно так: «хочу на море» или «Москва — Сочи»."
