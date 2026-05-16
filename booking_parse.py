"""Даты и маршрут из текста пользователя (без внешних API)."""

from __future__ import annotations

import calendar
import re
from datetime import date
from typing import Optional, Tuple

_MONTH_GENITIVE = {
    "января": 1,
    "февраля": 2,
    "марта": 3,
    "апреля": 4,
    "мая": 5,
    "июня": 6,
    "июля": 7,
    "августа": 8,
    "сентября": 9,
    "октября": 10,
    "ноября": 11,
    "декабря": 12,
}

_RX_WORD_DATE = re.compile(
    r"(\d{1,2})\s*(?:го)?\s*(января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)\b",
    re.I,
)
_RX_NUM_DATE = re.compile(r"\b(\d{1,2})[./-](\d{1,2})(?:[./-](\d{2,4}))?\b")
_RX_ROUTE = re.compile(r"([а-яё]{2,})\s*[-–—]\s*([а-яё]{2,})")
_SKIP_CITIES = frozenset({"из", "в", "на", "до", "и", "или"})


def extract_travel_date(text: str) -> Optional[str]:
    """«6 июля», «15 августа» или 07.06 / 7-6."""
    if not text:
        return None
    low = text.lower()
    m = _RX_WORD_DATE.search(low)
    if m:
        return f"{m.group(1)} {m.group(2).lower()}"
    m = _RX_NUM_DATE.search(low)
    if m:
        return m.group(0).replace("-", ".").replace("/", ".")
    return None


def parse_travel_date(date_hint: str, today: Optional[date] = None) -> Optional[date]:
    """Разбор слота даты в объект date (ближайшая будущая дата)."""
    today = today or date.today()
    if not date_hint:
        return None
    low = date_hint.lower().strip()

    m = _RX_WORD_DATE.search(low)
    if m:
        day = int(m.group(1))
        month = _MONTH_GENITIVE.get(m.group(2).lower())
        if not month:
            return None
        year = today.year
        last = calendar.monthrange(year, month)[1]
        day = min(day, last)
        try:
            cand = date(year, month, day)
        except ValueError:
            return None
        if cand < today:
            year += 1
            last = calendar.monthrange(year, month)[1]
            day = min(int(m.group(1)), last)
            cand = date(year, month, day)
        return cand

    m = _RX_NUM_DATE.search(low)
    if not m:
        return None
    d, mo = int(m.group(1)), int(m.group(2))
    if mo < 1 or mo > 12:
        return None
    y_raw = m.group(3)
    if y_raw:
        y = int(y_raw) if len(y_raw) == 4 else 2000 + int(y_raw)
    else:
        y = today.year
    last = calendar.monthrange(y, mo)[1]
    d = min(d, last)
    try:
        cand = date(y, mo, d)
    except ValueError:
        return None
    if not y_raw and cand < today:
        y += 1
        last = calendar.monthrange(y, mo)[1]
        d = min(int(m.group(1)), last)
        cand = date(y, mo, d)
    return cand


def departure_date_for_api(date_hint: str, today: Optional[date] = None) -> Optional[str]:
    """Дата вылета для API: YYYY-MM-DD."""
    d = parse_travel_date(date_hint, today)
    if d:
        return d.isoformat()
    return None


def departure_month_for_api(date_hint: str, today: Optional[date] = None) -> Optional[str]:
    """Месяц вылета для API: YYYY-MM (запасной вариант без дня)."""
    d = parse_travel_date(date_hint, today)
    if d:
        return f"{d.year}-{d.month:02d}"
    return None


def extract_route_cities(text: str) -> Optional[Tuple[str, str]]:
    m = _RX_ROUTE.search(text.lower())
    if not m:
        return None
    a, b = m.group(1), m.group(2)
    if a in _SKIP_CITIES or b in _SKIP_CITIES:
        return None
    return a, b


def split_route_label(route: str) -> Optional[Tuple[str, str]]:
    """Две части маршрута из строки вида «Москва — Пекин»."""
    if not route or not route.strip():
        return None
    for sep in ("—", "–", "-"):
        if sep in route:
            a, b = route.split(sep, 1)
            a, b = a.strip(), b.strip()
            if a and b:
                return a, b
    return None
