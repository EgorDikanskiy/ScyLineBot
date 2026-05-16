# SkyLine Bot

Telegram-бот (и консольный режим) для подбора авиабилетов на русском языке: естественный диалог, ML-классификация намерений, поиск по датасету диалогов, рекламный сценарий и цены через API Aviasales (Travelpayouts).

Курсовой проект: **интеллектуальный чат-бот продажи авиабилетов**.

## Возможности

- **Естественный диалог** — короткие реплики, по одному вопросу за шаг (откуда → куда → дата → обратно/класс).
- **Пожелания без города** — «хочу на море», «хочу в горы» с подсказками направлений.
- **Распознавание намерений** — TF-IDF + LinearSVC, эвристики (маршрут, даты, отпуск).
- **Поиск по диалогам** — типовые ответы из `data/sample_dialogues.txt` или полного `dialogues.txt`.
- **Aviasales** — до 6 вариантов с ценами, HTML-карточки и inline-кнопки на покупку.
- **Голос** — распознавание голосовых сообщений в Telegram (SpeechRecognition + pydub + ffmpeg).
- **Команды** — `/start`, `/reset`, `/help`, `/stats`.

## Стек

Python 3.10+ · python-telegram-bot · scikit-learn · Natasha · httpx · Travelpayouts Data API

## Быстрый старт

```bash
git clone https://github.com/<ваш-логин>/test-cursach.git
cd test-cursach

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Укажите TELEGRAM_BOT_TOKEN в .env

python main.py
```

Без токена Telegram запустится **консольный режим**:

```bash
python main.py console
```

### macOS: голосовые сообщения

```bash
brew install ffmpeg
```

Пакеты `SpeechRecognition`, `pydub`, `gTTS` уже в `requirements.txt`.

## Настройка (`.env`)

| Переменная | Нужна для | Описание |
|------------|-----------|----------|
| `TELEGRAM_BOT_TOKEN` | Telegram | Токен от [@BotFather](https://t.me/BotFather) |
| `TRAVELPAYOUTS_TOKEN` | Цены | [API-ключ Travelpayouts](https://app.travelpayouts.com/profile/api-token) |
| `DIALOGUES_PATH` | — | Путь к полному `dialogues.txt` (~133 МБ), иначе `data/sample_dialogues.txt` |
| `TELEGRAM_HTTP_TIMEOUT` | — | Таймаут HTTP к Telegram, сек. (по умолчанию 60) |
| `TELEGRAM_BOOTSTRAP_RETRIES` | — | Повторы при старте (по умолчанию 15) |
| `ENABLE_VOICE_REPLY` | — | `1` — ответ бота голосом через gTTS |

Пример:

```env
TELEGRAM_BOT_TOKEN=123456:ABC-DEF...
TRAVELPAYOUTS_TOKEN=ваш_ключ
```

Файл `.env` не коммитится — используйте `.env.example` как шаблон.

## Примеры диалога

**Классическое бронирование:**

```
> Привет
> Москва — Сочи
> 15 июля
> 22 июля
> эконом
```

**Отпуск без конкретного города:**

```
> Хочу на море
> из Москвы
> в конце июня
```

После заполнения слотов бот покажет ориентиры цен (если задан `TRAVELPAYOUTS_TOKEN`).

## Команды в Telegram

| Команда | Действие |
|---------|----------|
| `/start` | Приветствие и начало диалога |
| `/reset` | Сброс текущего подбора |
| `/help` | Справка и примеры |
| `/stats` | Статистика сессии |

## Структура проекта

```
├── main.py                 # Точка входа: Telegram или консоль
├── telegram_bot.py         # Обработчики Telegram, голос, клавиатуры
├── bot_core.py             # Сборка ответа за один ход
├── bot_reply.py            # BotReply, кнопки, follow-up
├── conversation.py         # Слоты бронирования, естественные реплики
├── intent_engine.py        # ML-классификатор и эвристики
├── dialogues.py            # Поиск по датасету диалогов
├── aviasales_client.py     # Aviasales / Travelpayouts
├── booking_parse.py        # Парсинг дат и маршрута
├── nlp_utils.py              # Очистка текста, Natasha
├── scenario.py             # Сессия, реклама, статистика
├── voice_extra.py          # Распознавание и синтез речи
├── config.py               # Намерения и шаблоны ответов
├── train_intent_model.py   # Переобучение классификатора
├── scripts/
│   └── generate_sample_dialogues.py
├── data/
│   ├── sample_dialogues.txt
│   └── intent_model.pkl    # готовая модель; пересоздаётся при отсутствии
├── .env.example
└── requirements.txt
```

## Переобучение модели

Готовая модель лежит в `data/intent_model.pkl`. При её отсутствии классификатор обучится автоматически при первом запуске.

Чтобы пересобрать датасет и модель вручную:

```bash
python scripts/generate_sample_dialogues.py
python train_intent_model.py
```

## Публикация на GitHub

```bash
git add .
git commit -m "Initial commit: SkyLine Bot coursework"
git remote add origin https://github.com/<ваш-логин>/<имя-репо>.git
git push -u origin main
```

Не добавляйте в репозиторий `.env`, `.venv` и полный `dialogues.txt` — они перечислены в `.gitignore`.

## Документация API

- [Aviasales Data API (Travelpayouts)](https://support.travelpayouts.com/hc/ru/articles/203956163)
- [python-telegram-bot](https://docs.python-telegram-bot.org/)

## Устранение неполадок

| Проблема | Что сделать |
|----------|-------------|
| `Timed out` при старте Telegram | VPN, увеличить `TELEGRAM_HTTP_TIMEOUT` |
| Нет блока с ценами | Проверить `TRAVELPAYOUTS_TOKEN`, даты и направление |
| Голос не распознаётся | `brew install ffmpeg`, перезапустить бота |
| Долгий первый запуск | Обучение модели или загрузка справочника городов |

## Лицензия

Учебный проект. При публикации укажите авторство в соответствии с требованиями вашего вуза.
