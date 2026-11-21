"""Speech-to-text through a Whisper-style ``/audio/transcriptions`` endpoint (Groq, OpenAI)."""

from typing import Any

import openai
from openai import OpenAI

from skillvoyage.audio.base import AudioClip, Transcript
from skillvoyage.config import ProviderSettings
from skillvoyage.errors import AudioError

_TIMEOUT_SECONDS = 60.0


class WhisperTranscriber:
    """Dedicated transcription endpoint: fast and cheap, but no free-form instructions."""

    def __init__(self, settings: ProviderSettings) -> None:
        self.name = f"{settings.name}:{settings.stt_model}"
        self._model = settings.stt_model
        self._client = OpenAI(
            api_key=settings.api_key,
            base_url=settings.base_url,
            timeout=_TIMEOUT_SECONDS,
            max_retries=1,
        )

    def transcribe(self, clip: AudioClip, language: str | None = None) -> Transcript:
        """Transcribe one recording; ``language`` is an ISO 639-1 hint such as ``"de"``."""
        kwargs: dict[str, Any] = {
            "model": self._model,
            "file": (f"audio.{clip.format}", clip.data),
            "temperature": 0,
            "response_format": "text",
        }
        if language:
            kwargs["language"] = language
        try:
            result = self._client.audio.transcriptions.create(**kwargs)
        except openai.OpenAIError as exc:
            msg = f"{self.name} transcription failed: {exc}"
            raise AudioError(msg) from exc
        return Transcript(str(result).strip(), self.name)
