"""Build speech clients from settings."""

from pathlib import Path

from skillvoyage.audio.base import SpeechToText, TextToSpeech
from skillvoyage.audio.chat_stt import ChatAudioTranscriber
from skillvoyage.audio.gtts_tts import GttsSpeaker
from skillvoyage.audio.router import FallbackSTT
from skillvoyage.audio.whisper_stt import WhisperTranscriber
from skillvoyage.config import Settings
from skillvoyage.errors import ConfigurationError


def build_stt_clients(settings: Settings) -> list[SpeechToText]:
    """Create one speech-to-text client per configured provider that supports it."""
    clients: list[SpeechToText] = []
    for provider in settings.providers:
        if provider.stt_kind == "chat":
            clients.append(ChatAudioTranscriber(provider))
        elif provider.stt_kind == "whisper":
            clients.append(WhisperTranscriber(provider))
    return clients


def build_stt(settings: Settings) -> SpeechToText:
    """Create a fallback chain over every configured speech-to-text provider.

    Raises:
        ConfigurationError: If no configured provider can transcribe audio.
    """
    clients = build_stt_clients(settings)
    if not clients:
        msg = "No speech-to-text provider configured. Set GEMINI_API_KEY or GROQ_API_KEY in .env."
        raise ConfigurationError(msg)
    return FallbackSTT(clients)


def build_tts(settings: Settings) -> TextToSpeech:
    """Create the text-to-speech engine (gTTS with an on-disk cache)."""
    return GttsSpeaker(Path(settings.tts_cache_dir))
