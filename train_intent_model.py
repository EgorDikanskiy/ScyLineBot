#!/usr/bin/env python3
"""Переобучение классификатора намерений (config + вопросы из sample_dialogues.txt)."""

from __future__ import annotations

from collections import Counter

from intent_engine import _build_training, train_vectorizer_clf


def main() -> None:
    x, y = _build_training(include_dialogues=True)
    print(f"Обучающая выборка: {len(x)} примеров")
    print("Распределение по намерениям:")
    for intent, count in sorted(Counter(y).items(), key=lambda t: -t[1]):
        print(f"  {intent}: {count}")

    train_vectorizer_clf(save=True, include_dialogues=True)
    print("Модель сохранена в data/intent_model.pkl")


if __name__ == "__main__":
    main()
