"""Очистка текста, опциональная лемматизация (Natasha), простой сентимент по словарю."""

from __future__ import annotations

import re
from typing import Optional

_NATASHA_OK: Optional[bool] = None
_segmenter = None
_emb = None
_morph_vocab = None
_morph_tagger = None

# Мини-словарь тональности (для отчёта: можно заменить на emo_dict с GitHub)
_SENTIMENT_LEX = {
    "люблю": 1.0,
    "нравится": 0.7,
    "отлично": 0.8,
    "ужасно": -0.9,
    "ненавижу": -1.0,
    "плохо": -0.6,
    "дорого": -0.4,
    "дешево": 0.3,
}


def _init_natasha() -> bool:
    global _NATASHA_OK, _segmenter, _emb, _morph_vocab, _morph_tagger
    if _NATASHA_OK is not None:
        return _NATASHA_OK
    try:
        from natasha import Doc, MorphVocab, NewsEmbedding, NewsMorphTagger, Segmenter

        _segmenter = Segmenter()
        _emb = NewsEmbedding()
        _morph_vocab = MorphVocab()
        _morph_tagger = NewsMorphTagger(_emb)
        _NATASHA_OK = True
    except Exception:
        _NATASHA_OK = False
    return bool(_NATASHA_OK)


def clear_phrase(phrase: str) -> str:
    phrase = phrase.lower().strip()
    phrase = re.sub(r"\s+", " ", phrase)
    alphabet = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя0123456789- "
    result = "".join(c for c in phrase if c in alphabet)
    return result.strip()


def lemmatize_phrase(text: str) -> str:
    if not text.strip():
        return clear_phrase(text)
    if not _init_natasha():
        return clear_phrase(text)
    from natasha import Doc

    doc = Doc(text)
    doc.segment(_segmenter)
    doc.tag_morph(_morph_tagger)
    lemmas = []
    for token in doc.tokens:
        token.lemmatize(_morph_vocab)
        lemmas.append(token.lemma or token.text.lower())
    return " ".join(lemmas)


def sentiment_score(text: str) -> float:
    """Шкала примерно от -1 до 1."""
    words = clear_phrase(text).split()
    if not words:
        return 0.0
    s = 0.0
    n = 0
    for w in words:
        if w in _SENTIMENT_LEX:
            s += _SENTIMENT_LEX[w]
            n += 1
    if n == 0:
        return 0.0
    return max(-1.0, min(1.0, s / n))


def natasha_available() -> bool:
    return _init_natasha()
