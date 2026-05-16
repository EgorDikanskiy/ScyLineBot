"""Обучение и предсказание намерений: TF-IDF символьные триграммы + LinearSVC + Левенштейн."""

from __future__ import annotations

import pickle
import re
from pathlib import Path
from typing import List, Optional, Tuple

import nltk
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC

from booking_parse import extract_travel_date
from config import BOT_CONFIG, HIST_THEME_LEN
from conversation import is_vacation_wish
from dialogues import _default_dialogues_path
from nlp_utils import clear_phrase

_MODEL_PATH = Path(__file__).resolve().parent / "data" / "intent_model.pkl"

# Срабатывает на свободные фразы вроде «Москва — Пекин», «хочу полететь в Японию»
_FLIGHT_WORDS = frozenset(
    {
        "билет",
        "билеты",
        "рейс",
        "рейсы",
        "перелет",
        "перелёт",
        "авиабилет",
        "авиа",
        "самолет",
        "самолёт",
        "полететь",
        "полечу",
        "лечу",
        "лететь",
        "летим",
        "вылет",
        "прилет",
        "прилёт",
        "бронь",
        "забронировать",
        "маршрут",
    }
)
# Подстроки в нижнем регистре (города/страны/регионы)
_FLIGHT_DEST_SUBSTR = (
    "япон",
    "токио",
    "осака",
    "китай",
    "пекин",
    "шанхай",
    "дубай",
    "турц",
    "стамбул",
    "европ",
    "париж",
    "лондон",
    "берлин",
    "сочи",
    "владивосток",
    "калининград",
    "коре",
    "сеул",
    "тайланд",
    "бангкок",
    "вьетнам",
    "нью-йорк",
    "ньюйорк",
    "санкт-петербург",
    "петербург",
    "спб",
    "екатеринбург",
    "новосибирск",
)


def _flight_booking_heuristic(text: str) -> bool:
    if not text or len(text) < 3:
        return False
    words = set(text.split())
    if words & _FLIGHT_WORDS:
        return True
    if re.search(r"[а-яё]{2,}\s*[-–—]\s*[а-яё]{2,}", text):
        return True
    for sub in _FLIGHT_DEST_SUBSTR:
        if sub in text:
            return True
    return False


def _booking_followup_heuristic(text: str) -> bool:
    """Короткие уточнения в теме бронирования: даты, класс, обратный билет."""
    if not text:
        return False
    if extract_travel_date(text):
        return True
    if re.search(r"\b\d{1,2}[./-]\d{1,2}\b", text):
        return True
    low = text.lower()
    keys = (
        "дат",
        "вылет",
        "обратно",
        "возврат",
        "эконом",
        "бизнес",
        "класс",
        "багаж",
        "одну сторону",
        "без обратн",
        "туда ",
    )
    if any(k in low for k in keys):
        return len(text) < 96
    if len(text) <= 22 and re.search(r"\d", text):
        return True
    return False


def _intent_matches_theme(intent_data: dict, theme: Optional[str]) -> bool:
    theme_app = intent_data.get("theme_app")
    if theme_app is None:
        return theme is None
    if "*" in theme_app:
        return True
    if theme is None:
        return False
    return theme in theme_app


def _validate_edit_distance(replica: str, intent: str) -> bool:
    examples = BOT_CONFIG["intents"][intent]["examples"]
    rep_words = set(replica.split())
    for example in examples:
        ex = clear_phrase(example)
        if not ex:
            continue
        dist = nltk.edit_distance(replica, ex)
        if ex in replica or replica in ex:
            return True
        ex_words = set(ex.split())
        if len(ex_words) >= 2 and ex_words <= rep_words:
            return True
        if len(ex) and dist / len(ex) <= 0.55:
            return True
    return False


def infer_intent_label(text: str) -> Optional[str]:
    """Разметка вопроса из датасета диалогов для дообучения классификатора."""
    t = clear_phrase(text)
    if not t or len(t) < 2:
        return None

    if any(w in t for w in ("привет", "здравств", "добрый", "доброе", "хай", "шалом")) and len(t) < 45:
        return "hello"
    if any(w in t for w in ("пока", "до свидан", "увидим", "всего хорош", "прощай", "на этом все")):
        if len(t) < 50:
            return "bye"
    if any(w in t for w in ("как тебя зовут", "кто ты", "представь", "твое имя", "твоё имя", "ты бот")):
        return "name"

    if t in ("да", "ага", "конечно", "ок", "подтверждаю") or t.startswith("да "):
        return "yes"
    if t in ("нет", "не надо", "откажусь") or t.startswith("нет "):
        return "no"

    if "страхов" in t or "приоритетн" in t:
        return "product_insurance"
    if "бизнес" in t and len(t) < 40:
        return "product_business"
    if "эконом" in t and len(t) < 35 and "москва" not in t:
        return "product_economy"
    if "дешев" in t and "билет" in t:
        return "product_economy"
    if "внутренн" in t and "рейс" in t:
        return "product_economy"
    if "дальн" in t and "маршрут" in t:
        return "product_business"

    if is_vacation_wish(t):
        return "travel_wish"

    if _booking_followup_heuristic(t) and not (
        _flight_booking_heuristic(t) and len(t) > 25
    ):
        return "booking_details"
    if _flight_booking_heuristic(t):
        return "search_flight"

    _SMALLTALK_PHRASES = (
        "как дела", "как ты", "что нового", "скучно", "погод", "расскажи",
        "ты кто", "ты живой", "ты умный", "ты бесполезен", "ты классный",
        "что умеешь", "что ты можеш", "покажи что умеешь", "помоги мне",
        "поговори", "давно не", "скажи что",
        "спасибо", "молодец", "отлично", "хорошего дня", "удачи",
        "не понял", "объясни", "интересно",
        "который час", "какой сегодня", "что посоветуешь",
        "почему небо", "расскажи анекдот", "что такое счасть",
        "всё плохо", "устал", "надоел", "стоп",
        "поговори со мной", "это всё что ты",
        "понял", "окей", "ладно", "хорошо", "всё",
        "ты не понимаешь", "завтра напишу", "на этом всё",
        "ты чат", "расскажи о себе", "сколько стоит жизнь",
        "как пройти",
    )
    if any(w in t for w in _SMALLTALK_PHRASES):
        return "smalltalk"
    return None


def _training_from_dialogues(path: Optional[Path] = None) -> Tuple[List[str], List[str]]:
    p = path or _default_dialogues_path()
    if not p.is_file():
        return [], []

    content = p.read_text(encoding="utf-8", errors="ignore")
    blocks = content.split("\n\n")
    x_text: List[str] = []
    y_labels: List[str] = []
    seen: set[str] = set()

    for block in blocks:
        lines = block.split("\n")[:2]
        if len(lines) != 2:
            continue
        q_line = lines[0]
        q = clear_phrase(q_line[2:] if q_line.startswith("- ") else q_line)
        if not q or q in seen:
            continue
        label = infer_intent_label(q)
        if not label or label not in BOT_CONFIG["intents"]:
            continue
        seen.add(q)
        x_text.append(q)
        y_labels.append(label)
    return x_text, y_labels


def _build_training(include_dialogues: bool = True) -> Tuple[List[str], List[str]]:
    x_text: List[str] = []
    y_labels: List[str] = []
    for intent, data in BOT_CONFIG["intents"].items():
        for example in data["examples"]:
            x_text.append(clear_phrase(example))
            y_labels.append(intent)

    if include_dialogues:
        dx, dy = _training_from_dialogues()
        known = set(x_text)
        for text, label in zip(dx, dy):
            if text not in known:
                x_text.append(text)
                y_labels.append(label)
                known.add(text)
    return x_text, y_labels


def train_vectorizer_clf(
    save: bool = True,
    include_dialogues: bool = True,
) -> Tuple[TfidfVectorizer, LinearSVC]:
    x_text, y = _build_training(include_dialogues=include_dialogues)
    vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(3, 3))
    x = vectorizer.fit_transform(x_text)
    clf = LinearSVC()
    clf.fit(x, y)
    if save:
        _MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_MODEL_PATH, "wb") as f:
            pickle.dump((vectorizer, clf), f)
    return vectorizer, clf


def load_or_train() -> Tuple[TfidfVectorizer, LinearSVC]:
    if _MODEL_PATH.is_file():
        with open(_MODEL_PATH, "rb") as f:
            return pickle.load(f)
    return train_vectorizer_clf()


def classify_intent_by_theme(
    replica: str,
    vectorizer: TfidfVectorizer,
    clf: LinearSVC,
    theme: Optional[str],
) -> Optional[str]:
    replica_c = clear_phrase(replica)
    if not replica_c:
        return None

    allowed: List[str] = []
    for intent, data in BOT_CONFIG["intents"].items():
        if _intent_matches_theme(data, theme):
            allowed.append(intent)
    if not allowed:
        return None

    if "travel_wish" in allowed and is_vacation_wish(replica_c):
        return "travel_wish"

    if "search_flight" in allowed and _flight_booking_heuristic(replica_c):
        return "search_flight"

    if "booking_details" in allowed and _booking_followup_heuristic(replica_c):
        if is_vacation_wish(replica_c):
            return "travel_wish"
        return "booking_details"

    pred = clf.predict(vectorizer.transform([replica_c]))[0]
    if pred in allowed and _validate_edit_distance(replica_c, pred):
        return pred

    best: Optional[str] = None
    best_ratio = 1.0
    for intent in allowed:
        for example in BOT_CONFIG["intents"][intent]["examples"]:
            ex = clear_phrase(example)
            if not ex:
                continue
            ratio = nltk.edit_distance(replica_c, ex) / len(ex)
            if ratio < best_ratio and ratio < 0.45:
                best_ratio = ratio
                best = intent
    return best


def classify_intent(
    replica: str,
    hist_theme: List[str],
    vectorizer: TfidfVectorizer,
    clf: LinearSVC,
) -> Tuple[Optional[str], List[str]]:
    """Возвращает (intent, обновлённая hist_theme)."""
    new_hist = list(hist_theme)
    intent: Optional[str] = None
    lev = 0

    for theme in new_hist:
        intent = classify_intent_by_theme(replica, vectorizer, clf, theme)
        if intent is not None:
            break
        lev += 1

    if intent is None:
        intent = classify_intent_by_theme(replica, vectorizer, clf, None)
    else:
        if lev > 0:
            new_hist = new_hist[lev:]

    if intent is not None:
        gen = BOT_CONFIG["intents"][intent].get("theme_gen")
        if gen and gen not in new_hist:
            new_hist.insert(0, gen)
            if len(new_hist) > HIST_THEME_LEN:
                new_hist.pop()

    return intent, new_hist
