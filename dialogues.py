"""Загрузка dialogues.txt и поиск ответа по близости (как в методичке)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import nltk

from nlp_utils import clear_phrase

Pair = List[str]  # [question, answer]


def _default_dialogues_path() -> Path:
    env = os.environ.get("DIALOGUES_PATH")
    if env:
        return Path(env)
    root = Path(__file__).resolve().parent
    if (root / "dialogues.txt").is_file():
        return root / "dialogues.txt"
    return root / "data" / "sample_dialogues.txt"


def load_structured_dialogues(
    path: Optional[Path] = None,
    per_word_cap: int = 800,
) -> Dict[str, List[Pair]]:
    p = path or _default_dialogues_path()
    if not p.is_file():
        return {}

    content = p.read_text(encoding="utf-8", errors="ignore")
    blocks = content.split("\n\n")
    dialogues_raw = [b.split("\n")[:2] for b in blocks]

    filtered: List[Pair] = []
    seen_q = set()
    for d in dialogues_raw:
        if len(d) != 2:
            continue
        q_line, a_line = d
        q = clear_phrase(q_line[2:] if q_line.startswith("- ") else q_line)
        ans = a_line[2:] if a_line.startswith("- ") else a_line
        ans = ans.strip()
        if q and q not in seen_q:
            seen_q.add(q)
            filtered.append([q, ans])

    structured: Dict[str, List[Pair]] = {}
    for question, answer in filtered:
        for word in set(question.split()):
            if not word:
                continue
            structured.setdefault(word, []).append([question, answer])

    structured_cut: Dict[str, List[Pair]] = {}
    for word, pairs in structured.items():
        pairs.sort(key=lambda pair: len(pair[0]))
        structured_cut[word] = pairs[:per_word_cap]
    return structured_cut


def generate_answer_from_dialogues(
    replica: str,
    structured: Dict[str, List[Pair]],
) -> Optional[str]:
    if not structured:
        return None
    rep = clear_phrase(replica)
    if not rep:
        return None
    words = set(rep.split())
    mini: List[Pair] = []
    seen: set[Tuple[str, str]] = set()
    for w in words:
        for pair in structured.get(w, []):
            key = (pair[0], pair[1])
            if key not in seen:
                seen.add(key)
                mini.append(pair)

    answers: List[Tuple[float, str]] = []
    for question, answer in mini:
        if not question:
            continue
        len_ratio = abs(len(rep) - len(question)) / len(question)
        if len_ratio >= 0.25:
            continue
        dist = nltk.edit_distance(rep, question)
        weighted = dist / len(question)
        if weighted < 0.22:
            answers.append((weighted, answer))
    if not answers:
        return None
    return min(answers, key=lambda t: t[0])[1]
