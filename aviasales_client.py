"""
Клиент к API данных Aviasales / Travelpayouts (партнёрский токен).
Документация: https://support.travelpayouts.com/hc/ru/articles/203956163-...
Эндпоинт: aviasales/v3/prices_for_dates (кэш поисков, не live GDS).
"""

from __future__ import annotations

import html
import logging
import os
from datetime import date, datetime
from typing import Any, List, Optional, Tuple

import httpx

from bot_reply import BotReply, TicketButton
from booking_parse import (
    departure_date_for_api,
    departure_month_for_api,
    parse_travel_date,
    split_route_label,
)
from nlp_utils import clear_phrase
from scenario import SessionState

logger = logging.getLogger(__name__)

CITIES_JSON = "https://api.travelpayouts.com/data/ru/cities.json"
PRICES_FOR_DATES = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"
AVIASALES_SITE = "https://www.aviasales.ru"
MAX_DISPLAY_OFFERS = 6
API_FETCH_LIMIT = 30

# Запасной словарь, если cities.json недоступен
_CITY_ALIASES = {
    # Москва и СПб
    "москва": "MOW", "москвы": "MOW", "москву": "MOW",
    "санкт-петербург": "LED", "петербург": "LED", "питер": "LED", "спб": "LED",
    # Юг России
    "сочи": "AER", "анапа": "AAQ", "краснодар": "KRR",
    "ростов": "ROV", "ростов-на-дону": "ROV",
    "ставрополь": "STW", "минеральные воды": "MRV", "минводы": "MRV",
    "нальчик": "NAL", "махачкала": "MCX",
    "астрахань": "ASF", "волгоград": "VOG",
    # Центр России
    "воронеж": "VOZ", "белгород": "EGO", "тамбов": "TBW",
    "липецк": "LPK", "курск": "URS", "тула": "TYA",
    "рязань": "RZN", "смоленск": "LNX", "калуга": "KLF",
    "тверь": "KLD", "ярославль": "IAR", "иваново": "IWA", "владимир": "EIE",
    # Поволжье
    "казань": "KZN", "самара": "KUF",
    "нижний новгород": "GOJ", "нижний": "GOJ",
    "саратов": "RTW", "ульяновск": "ULV",
    "пенза": "PEZ", "чебоксары": "CSY",
    # Урал
    "екатеринбург": "SVX",
    "челябинск": "CEK", "пермь": "PEE", "тюмень": "TJM",
    "уфа": "UFA", "оренбург": "REN", "магнитогорск": "MQF",
    # Сибирь
    "новосибирск": "OVB", "красноярск": "KJA",
    "омск": "OMS", "томск": "TOF", "барнаул": "BAX",
    "иркутск": "IKT", "улан-удэ": "UUD", "чита": "HTA",
    # Дальний Восток
    "якутск": "YKS", "магадан": "GDX",
    "владивосток": "VVO", "хабаровск": "KHV",
    "благовещенск": "BQS", "южно-сахалинск": "UUS",
    "петропавловск-камчатский": "PKC",
    # Северо-Запад
    "мурманск": "MMK", "архангельск": "ARH",
    "петрозаводск": "PES", "сыктывкар": "SCW",
    "калининград": "KGD", "вологда": "VGD",
    # Горнолыжные / курортные (ближайший аэропорт)
    "шерегеш": "OVB",          # ближайший с прямыми рейсами — Новосибирск или Кемерово
    "домбай": "MRV",            # Минеральные Воды
    "архыз": "MRV",
    "красная поляна": "AER",    # Сочи (Адлер)
    "роза хутор": "AER",
    # Ближнее зарубежье — СНГ
    "минск": "MSQ", "беларусь": "MSQ",
    "киев": "IEV", "одесса": "ODS",
    "тбилиси": "TBS", "батуми": "BUS", "кутаиси": "KUT",
    "ереван": "EVN",
    "баку": "GYD",
    "алматы": "ALA", "алма-ата": "ALA", "астана": "NQZ",
    "ташкент": "TAS", "самарканд": "SKD",
    "бишкек": "FRU", "душанбе": "DYU",
    # Турция
    "турция": "AYT", "анталья": "AYT",
    "стамбул": "IST", "бодрум": "BJV", "даламан": "DLM",
    # Египет
    "египет": "HRG", "хургада": "HRG",
    "шарм-эль-шейх": "SSH",
    # ОАЭ
    "дубай": "DXB", "оаэ": "DXB", "абу-даби": "AUH",
    # Азия
    "бангкок": "BKK", "таиланд": "BKK", "пхукет": "HKT",
    "токио": "TYO", "осака": "KIX", "япония": "TYO",
    "пекин": "BJS", "шанхай": "SHA", "китай": "BJS",
    "гоа": "GOI", "дели": "DEL", "мумбаи": "BOM", "индия": "DEL",
    "ханой": "HAN", "хошимин": "SGN", "вьетнам": "HAN",
    "мальдивы": "MLE",
    # Европа
    "париж": "PAR", "франция": "PAR",
    "лондон": "LON", "великобритания": "LON",
    "берлин": "BER", "германия": "BER", "мюнхен": "MUC",
    "рим": "FCO", "италия": "FCO", "милан": "MXP", "венеция": "VCE",
    "барселона": "BCN", "мадрид": "MAD", "испания": "MAD",
    "афины": "ATH", "греция": "ATH", "крит": "HER",
    "лимассол": "LCA", "кипр": "LCA",
    "амстердам": "AMS", "нидерланды": "AMS",
    "прага": "PRG", "чехия": "PRG",
    "вена": "VIE", "австрия": "VIE",
    "цюрих": "ZRH", "женева": "GVA", "швейцария": "ZRH",
    # Америка
    "нью-йорк": "JFK", "сша": "JFK",
    "лос-анджелес": "LAX", "майами": "MIA", "чикаго": "ORD",
    "торонто": "YYZ", "ванкувер": "YVR", "канада": "YYZ",
    "гавана": "HAV", "куба": "HAV",
}

_cities_rows: Optional[List[dict[str, Any]]] = None


def _valid_iata(code: str) -> bool:
    return isinstance(code, str) and len(code) == 3 and code.isascii() and code.isalpha()


def _load_cities() -> List[dict[str, Any]]:
    global _cities_rows
    if _cities_rows is not None:
        return _cities_rows
    try:
        with httpx.Client(timeout=45.0, headers={"Accept-Encoding": "gzip, deflate"}) as client:
            r = client.get(CITIES_JSON)
            r.raise_for_status()
            _cities_rows = r.json()
    except Exception as exc:
        logger.warning("Не загружен cities.json (%s), только алиасы.", exc)
        _cities_rows = []
    return _cities_rows


def resolve_city_iata(name: str) -> Optional[str]:
    """Название города (рус.) → IATA кода города (3 латинские буквы)."""
    n = clear_phrase(name).lower().strip()
    if not n:
        return None
    if n in _CITY_ALIASES:
        return _CITY_ALIASES[n]

    cities = _load_cities()
    exact: List[dict[str, Any]] = []
    partial: List[dict[str, Any]] = []
    for c in cities:
        if not c.get("has_flightable_airport"):
            continue
        code = c.get("code") or ""
        if not _valid_iata(code):
            continue
        cn = (c.get("name") or "").lower()
        if cn == n:
            exact.append(c)
        elif cn.startswith(n) or n in cn:
            partial.append(c)

    if len(exact) == 1:
        return str(exact[0]["code"]).upper()
    if exact:
        exact.sort(key=lambda x: len(str(x.get("name", ""))))
        return str(exact[0]["code"]).upper()
    if len(partial) == 1:
        return str(partial[0]["code"]).upper()
    if partial:
        partial.sort(key=lambda x: len(str(x.get("name", ""))))
        return str(partial[0]["code"]).upper()
    return _CITY_ALIASES.get(n)


def fetch_prices_for_dates(
    *,
    origin: str,
    destination: str,
    departure_at: str,
    return_at: Optional[str],
    token: str,
    limit: int = 5,
    page: int = 1,
) -> Tuple[bool, List[dict[str, Any]], Optional[str], str]:
    """
    Возвращает (success, data_list, error_message, currency).
    departure_at / return_at — YYYY-MM или YYYY-MM-DD (как в документации).

    В официальных примерах Travelpayouts для запроса с return_at указано one_way=true,
    а не false; иначе API часто отвечает 400.
    """
    params: dict[str, str] = {
        "origin": origin.upper(),
        "destination": destination.upper(),
        "departure_at": departure_at,
        "unique": "false",
        "sorting": "price",
        "direct": "false",
        "currency": "rub",
        "limit": str(limit),
        "page": str(page),
        "one_way": "true",
        "market": "ru",
    }
    if return_at:
        params["return_at"] = return_at

    headers = {
        "Accept-Encoding": "gzip, deflate",
        "X-Access-Token": token,
    }

    try:
        with httpx.Client(timeout=35.0, headers=headers) as client:
            r = client.get(PRICES_FOR_DATES, params=params)
            if r.status_code >= 400:
                detail = r.text[:800]
                try:
                    body = r.json()
                    if isinstance(body, dict) and body.get("error"):
                        detail = str(body.get("error"))
                except Exception:
                    pass
                return False, [], f"HTTP {r.status_code}: {detail}", "rub"
            payload = r.json()
    except httpx.HTTPError as exc:
        return False, [], str(exc), "rub"
    except ValueError as exc:
        return False, [], str(exc), "rub"

    if not payload.get("success"):
        err = payload.get("error") or "unknown"
        return False, [], str(err), str(payload.get("currency") or "rub")

    data = payload.get("data") or []
    if not isinstance(data, list):
        data = []
    cur = str(payload.get("currency") or "rub")
    return True, data, None, cur


def _fmt_money(amount: Any) -> str:
    try:
        n = int(amount)
    except (TypeError, ValueError):
        return str(amount)
    return f"{n:,}".replace(",", " ")


def _fmt_dt(iso: Optional[str]) -> str:
    if not iso:
        return "—"
    s = str(iso).strip()
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        return dt.strftime("%d.%m.%Y · %H:%M")
    except (ValueError, TypeError):
        return s[:16].replace("T", " ").replace("+", " ")


def _fmt_minutes(minutes: Any) -> str:
    if minutes is None:
        return "—"
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return str(minutes)
    if m <= 0:
        return "—"
    h, mm = divmod(m, 60)
    parts: List[str] = []
    if h:
        parts.append(f"{h} ч")
    if mm:
        parts.append(f"{mm} мин")
    return " ".join(parts) if parts else "—"


def _currency_label(cur: str) -> str:
    c = (cur or "rub").lower()
    if c in ("rub", "rur"):
        return "₽"
    return c.upper()


def _parse_offer_departure(iso: Optional[str]) -> Optional[date]:
    if not iso:
        return None
    s = str(iso).strip()
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        return datetime.fromisoformat(s).date()
    except (ValueError, TypeError):
        return None


def _sort_offers_by_target_day(
    rows: List[dict[str, Any]], target: Optional[date]
) -> List[dict[str, Any]]:
    if not target or not rows:
        return rows

    def _key(item: dict[str, Any]) -> tuple[int, Any]:
        dep = _parse_offer_departure(item.get("departure_at"))
        if dep is None:
            return (9999, item.get("price") or 0)
        return (abs((dep - target).days), item.get("price") or 0)

    return sorted(rows, key=_key)


def _route_city_names(session: SessionState) -> Optional[Tuple[str, str]]:
    origin = session.pending_origin.strip()
    dest = session.pending_dest.strip()
    if origin and dest:
        return origin, dest
    legs = split_route_label(session.pending_route or "")
    if legs:
        return legs[0], legs[1]
    return None


def _fmt_month_ru(ym: str) -> str:
    """2026-07 → «июль 2026»."""
    names = (
        "",
        "янв.",
        "февр.",
        "мар.",
        "апр.",
        "мая",
        "июн.",
        "июл.",
        "авг.",
        "сен.",
        "окт.",
        "нояб.",
        "дек.",
    )
    try:
        y, m = ym.split("-", 1)
        mi = int(m)
        if 1 <= mi <= 12:
            return f"{names[mi]} {y}"
    except (ValueError, IndexError):
        pass
    return ym


def _esc(text: str) -> str:
    return html.escape(str(text), quote=False)


def _offer_url(item: dict[str, Any]) -> str:
    link = (item.get("link") or "").strip()
    if not link:
        return ""
    if link.startswith("/"):
        return f"{AVIASALES_SITE}{link}"
    if link.startswith("http"):
        return link
    return ""


def _search_url_fallback(origin: str, dest: str, dep: Optional[date]) -> str:
    """Ссылка на поиск Aviasales, если в кэше нет link у оффера."""
    if dep:
        return f"{AVIASALES_SITE}/search/{origin.upper()}{dep.day:02d}{dep.month:02d}{dest.upper()}1"
    return f"{AVIASALES_SITE}/search/{origin.upper()}{dest.upper()}1"


def _row_dedupe_key(item: dict[str, Any]) -> tuple:
    return (
        item.get("departure_at"),
        item.get("price"),
        item.get("airline"),
        item.get("flight_number"),
        item.get("origin_airport"),
        item.get("destination_airport"),
    )


def _merge_offer_rows(*groups: List[dict[str, Any]]) -> List[dict[str, Any]]:
    out: List[dict[str, Any]] = []
    seen: set[tuple] = set()
    for group in groups:
        for row in group:
            key = _row_dedupe_key(row)
            if key in seen:
                continue
            seen.add(key)
            out.append(row)
    return out


def _fetch_offer_rows(
    *,
    origin: str,
    dest: str,
    dep_param: str,
    dep_day: Optional[str],
    ret_param: Optional[str],
    token: str,
) -> Tuple[List[dict[str, Any]], str, Optional[str]]:
    """Несколько страниц кэша + запасной запрос по месяцу, если мало результатов."""
    currency = "rub"
    err_last: Optional[str] = None
    merged: List[dict[str, Any]] = []

    for page in (1, 2):
        ok, rows, err, cur = fetch_prices_for_dates(
            origin=origin,
            destination=dest,
            departure_at=dep_param,
            return_at=ret_param,
            token=token,
            limit=API_FETCH_LIMIT,
            page=page,
        )
        if ok and rows:
            merged = _merge_offer_rows(merged, rows)
            currency = cur
        elif err:
            err_last = err

    if len(merged) < MAX_DISPLAY_OFFERS and dep_day and len(dep_day) >= 7:
        month = dep_day[:7]
        if month != dep_param:
            ok, rows, err, cur = fetch_prices_for_dates(
                origin=origin,
                destination=dest,
                departure_at=month,
                return_at=ret_param,
                token=token,
                limit=API_FETCH_LIMIT,
            )
            if ok and rows:
                merged = _merge_offer_rows(merged, rows)
                currency = cur
            elif err and not merged:
                err_last = err

    return merged, currency, err_last


def _transfers_label(count: Any) -> str:
    try:
        n = int(count)
    except (TypeError, ValueError):
        return "пересадки уточняйте на сайте"
    if n <= 0:
        return "прямой рейс"
    if n == 1:
        return "1 пересадка"
    return f"{n} пересадки"


def _button_label(price: Any, cur_sym: str, dep_at: Optional[str], airline: str) -> str:
    parts = [f"🎫 {_fmt_money(price)} {cur_sym}"]
    if dep_at:
        parts.append(dep_at[:10])  # DD.MM.YYYY
    if airline:
        parts.append(airline)
    label = " · ".join(parts)
    return label[:64]


def _format_offer_card(
    i: int,
    item: dict[str, Any],
    currency: str,
    fallback_url: str,
) -> Tuple[str, TicketButton]:
    price = item.get("price")
    dep_at = item.get("departure_at")
    tr = item.get("transfers")
    dur_to = item.get("duration_to")
    airline = (item.get("airline") or "").strip()
    fn = (item.get("flight_number") or "").strip()
    oa = item.get("origin_airport") or "?"
    da = item.get("destination_airport") or "?"
    cur_sym = _currency_label(currency)
    dep_str = _fmt_dt(str(dep_at) if dep_at else "")

    flight = f"{airline} {fn}".strip() or "рейс"
    line = (
        f"<b>{i}.</b> 💰 <b>{_fmt_money(price)} {cur_sym}</b> · "
        f"🕐 {_esc(dep_str)} · 🛫 {_esc(oa)}→{_esc(da)} · "
        f"✈️ {_esc(flight)} · {_esc(_transfers_label(tr))}"
    )
    if dur_to:
        line += f" · ⏱ {_esc(_fmt_minutes(dur_to))}"

    url = _offer_url(item) or fallback_url
    btn = TicketButton(_button_label(price, cur_sym, dep_str, airline), url)
    return line, btn


def _aviasales_plain_block(title: str, body: str) -> BotReply:
    return BotReply.plain(f"\n\n✈️ {title}\n{'─' * 22}\n{body}")


def search_offers_for_session(session: SessionState) -> Optional[BotReply]:
    """
    Формирует блок с ценами из кэша Aviasales или пустую строку.
    Нужны: TRAVELPAYOUTS_TOKEN, маршрут в слотах, дата вылета.
    """
    token = os.environ.get("TRAVELPAYOUTS_TOKEN", "").strip()
    if not token:
        return None

    if not session.pending_departure:
        return None

    cities = _route_city_names(session)
    if not cities:
        return None
    origin_name, dest_name = cities

    origin = resolve_city_iata(origin_name)
    dest = resolve_city_iata(dest_name)
    if not origin or not dest:
        logger.debug("IATA не найден: %r / %r", origin_name, dest_name)
        return None

    if origin.upper() == dest.upper():
        return _aviasales_plain_block(
            "Уточните маршрут",
            f"Города вылета и прилёта совпадают ({origin_name} → {dest_name}).\n"
            "Например: «Москва — Сочи».",
        )

    dep_day = departure_date_for_api(session.pending_departure)
    dep_param = dep_day or departure_month_for_api(session.pending_departure)
    if not dep_param:
        return None

    target_date = parse_travel_date(session.pending_departure)

    need_return = session.pending_return and session.pending_return != "не нужен"
    ret_param: Optional[str] = None
    if need_return:
        ret_param = (
            departure_date_for_api(session.pending_return)
            or departure_month_for_api(session.pending_return)
        )

    rows, cur, err = _fetch_offer_rows(
        origin=origin,
        dest=dest,
        dep_param=dep_param,
        dep_day=dep_day,
        ret_param=ret_param,
        token=token,
    )

    if not rows and dest == "TYO":
        rows, cur, err = _fetch_offer_rows(
            origin=origin,
            dest="NRT",
            dep_param=dep_param,
            dep_day=dep_day,
            ret_param=ret_param,
            token=token,
        )

    if not rows:
        if err and "equal" in (err or "").lower():
            return _aviasales_plain_block(
                "Уточните маршрут",
                "Укажите разные города вылета и прилёта.",
            )
        if err:
            logger.warning("Aviasales API: %s", err)
        return BotReply(
            text=(
                "✈️ <b>Aviasales</b>\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "😔 За эту дату в кэше пусто.\n"
                "Попробуйте соседний день или откройте поиск на сайте."
            ),
            parse_mode="HTML",
            buttons=[TicketButton("🔍 Поиск на Aviasales.ru", AVIASALES_SITE)],
        )

    rows = _sort_offers_by_target_day(rows, target_date)[:MAX_DISPLAY_OFFERS]
    fallback_url = _search_url_fallback(origin, dest, target_date)
    n = len(rows)

    if dep_day:
        period = session.pending_departure
    else:
        period = _fmt_month_ru(dep_param[:7] if len(dep_param) >= 7 else dep_param)

    ret_html = ""
    if need_return and session.pending_return:
        ret_html = f"\n🔙 Обратно: <b>{_esc(session.pending_return)}</b>"

    header = (
        f"✈️ <b>Aviasales</b> · <b>{n}</b> "
        f"{_plural_variants(n)}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"🛫 <b>{_esc(origin_name)} → {_esc(dest_name)}</b>\n"
        f"📅 Вылет: <b>{_esc(period)}</b>{ret_html}\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )

    cards: List[str] = []
    buttons: List[TicketButton] = []
    for idx, row in enumerate(rows, 1):
        card, btn = _format_offer_card(idx, row, cur, fallback_url)
        cards.append(card)
        buttons.append(btn)

    buttons.append(TicketButton("🌐 Ещё варианты на Aviasales", AVIASALES_SITE))

    return BotReply(
        text=header + "\n\n" + "\n".join(cards),
        parse_mode="HTML",
        buttons=buttons,
    )


def _plural_variants(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return "вариант"
    if 2 <= n % 10 <= 4 and (n % 100 < 10 or n % 100 >= 20):
        return "варианта"
    return "вариантов"
