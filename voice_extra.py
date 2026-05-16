"""Распознавание голоса из Telegram (voice / audio → текст)."""

from __future__ import annotations

import io
import logging
import tempfile
from pathlib import Path
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

_MISSING: list[str] = []


def _check_deps() -> Tuple[bool, list[str]]:
    global _MISSING
    if _MISSING:
        return (len(_MISSING) == 0, list(_MISSING))

    missing: list[str] = []
    try:
        import speech_recognition  # noqa: F401
    except ImportError:
        missing.append("SpeechRecognition")

    try:
        from pydub import AudioSegment  # noqa: F401
    except ImportError:
        missing.append("pydub")

    _MISSING = missing
    return (len(missing) == 0, missing)


def voice_input_ready() -> bool:
    ok, _ = _check_deps()
    return ok


def voice_missing_hint() -> str:
    ok, missing = _check_deps()
    if ok:
        return ""
    parts = [f"pip install {' '.join(missing)}"]
    parts.append("и установите ffmpeg (macOS: brew install ffmpeg)")
    return "; ".join(parts)


def transcribe_telegram_ogg(ogg_bytes: bytes) -> Optional[str]:
    """Совместимость: голосовое сообщение Telegram (OGG Opus)."""
    return transcribe_audio_bytes(ogg_bytes, fmt="ogg")


def transcribe_audio_bytes(data: bytes, fmt: str = "ogg") -> Optional[str]:
    """
    Распознаёт речь через Google Speech Recognition (ru-RU).
    fmt: ogg, mp3, m4a, wav и др. — что понимает pydub + ffmpeg.
    """
    ok, missing = _check_deps()
    if not ok:
        logger.warning("Голос: нет зависимостей: %s", ", ".join(missing))
        return None
    if not data:
        return None

    import speech_recognition as sr
    from pydub import AudioSegment

    fmt = (fmt or "ogg").lower().lstrip(".")

    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / f"input.{fmt}"
        wav_path = Path(tmp) / "voice.wav"
        src.write_bytes(data)
        try:
            sound = AudioSegment.from_file(src, format=fmt)
            sound = sound.set_channels(1).set_frame_rate(16_000)
            sound.export(wav_path, format="wav")
        except Exception as exc:
            logger.warning("Не удалось декодировать аудио (%s): %s", fmt, exc)
            return None

        recognizer = sr.Recognizer()
        try:
            with sr.AudioFile(str(wav_path)) as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.2)
                audio = recognizer.record(source)
            text = recognizer.recognize_google(audio, language="ru-RU")
            text = (text or "").strip()
            return text if text else None
        except sr.UnknownValueError:
            logger.info("Речь не распознана (тишина или неразборчиво)")
            return None
        except sr.RequestError as exc:
            logger.warning("Ошибка сервиса распознавания: %s", exc)
            return None
        except Exception as exc:
            logger.warning("Ошибка распознавания: %s", exc)
            return None


def guess_audio_format(mime_type: Optional[str], file_name: Optional[str]) -> str:
    if mime_type:
        low = mime_type.lower()
        if "ogg" in low:
            return "ogg"
        if "mpeg" in low or "mp3" in low:
            return "mp3"
        if "mp4" in low or "m4a" in low:
            return "m4a"
        if "wav" in low:
            return "wav"
    if file_name and "." in file_name:
        return file_name.rsplit(".", 1)[-1].lower()
    return "ogg"


def synthesize_reply_wav(text: str) -> Optional[bytes]:
    """Опциональный ответ голосом (gTTS → mp3 bytes)."""
    try:
        from gtts import gTTS
    except ImportError:
        return None
    buf = io.BytesIO()
    try:
        short = text[:400] if len(text) > 400 else text
        tts = gTTS(text=short, lang="ru")
        tts.write_to_fp(buf)
        return buf.getvalue()
    except Exception:
        return None
