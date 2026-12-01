"""
audio_transcriber.py
Lightweight, resilient Speech-to-Text (STT) engine for Discord Voice Notes.
Processes Discord mobile voice notes (.ogg / Opus) and audio uploads (.mp3, .wav, .m4a)
using Groq's official 100% free Whisper tier (whisper-large-v3-turbo) or OpenAI/OpenRouter fallbacks.
Designed strictly under Ponytail principles: uses standard httpx, requires zero bulky local
C-dependencies or ffmpeg binaries.
"""

import logging
import os
from typing import Optional

import httpx

from config import GROQ_API_KEY, OPENROUTER_API_KEY

logger = logging.getLogger("legal_bot.audio")


async def transcribe_audio_bytes(
    audio_bytes: bytes,
    filename: str = "voice-message.ogg",
    language: str = "en"
) -> Optional[str]:
    """
    Transcribes raw audio bytes into English text.
    Handles Discord voice messages (.ogg opus) directly via multi-part HTTP POST.
    Returns: Transcribed text string or None on failure.
    """
    if not audio_bytes or len(audio_bytes) < 100:
        logger.warning("Audio payload too small or empty.")
        return None

    # Determine MIME type from filename extension
    ext = os.path.splitext(filename)[1].lower()
    mime_map = {
        ".ogg": "audio/ogg",
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".m4a": "audio/m4a",
        ".webm": "audio/webm",
        ".flac": "audio/flac"
    }
    content_type = mime_map.get(ext, "audio/ogg")

    # 1. Primary Engine: Groq Free Whisper API (whisper-large-v3-turbo)
    if GROQ_API_KEY:
        try:
            url = "https://api.groq.com/openai/v1/audio/transcriptions"
            headers = {"Authorization": f"Bearer {GROQ_API_KEY}"}
            files = {
                "file": (filename, audio_bytes, content_type)
            }
            data = {
                "model": "whisper-large-v3-turbo",
                "temperature": "0.0",
                "response_format": "json"
            }
            if language:
                data["language"] = language

            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, headers=headers, files=files, data=data)
                if resp.status_code == 200:
                    result = resp.json()
                    transcription = result.get("text", "").strip()
                    logger.info(f"Groq Whisper transcription success ({len(transcription)} chars)")
                    return transcription
                else:
                    logger.warning(f"Groq Whisper HTTP {resp.status_code}: {resp.text}")
        except Exception as e:
            logger.error(f"Groq Whisper transcription failed: {e}")

    # 2. Secondary Engine: OpenAI Whisper API (if OPENAI_API_KEY configured)
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if openai_key:
        try:
            url = "https://api.openai.com/v1/audio/transcriptions"
            headers = {"Authorization": f"Bearer {openai_key}"}
            files = {"file": (filename, audio_bytes, content_type)}
            data = {"model": "whisper-1"}
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, headers=headers, files=files, data=data)
                if resp.status_code == 200:
                    result = resp.json()
                    transcription = result.get("text", "").strip()
                    logger.info(f"OpenAI Whisper transcription success ({len(transcription)} chars)")
                    return transcription
                else:
                    logger.warning(f"OpenAI Whisper HTTP {resp.status_code}: {resp.text}")
        except Exception as e:
            logger.error(f"OpenAI Whisper transcription failed: {e}")

    logger.warning("No audio transcription API key configured (GROQ_API_KEY or OPENAI_API_KEY).")
    return None
