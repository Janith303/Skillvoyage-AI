"""Speech-to-text through a multimodal chat model (Gemini and similar), via ``input_audio``."""

import base64
from typing import Any

import openai
from openai import OpenAI

from skillvoyage.audio.base import AudioClip, Transcript
from skillvoyage.config import ProviderSettings
from skillvoyage.errors import AudioError

_TIMEOUT_SECONDS = 60.0
_MAX_INLINE_BYTES = 10 * 1024 * 1024
"""Inline audio is base64-encoded in the request; keep clips small (exam answers are short)."""

_PROMPT = (
    "Transcribe this audio exactly as spoken, in the language that was spoken. "
    "Do not translate, summarise or add commentary. If nothing intelligible was said, "
    "reply with an empty string. Output only the transcript."
)


class ChatAudioTranscriber:
    """Sends the clip to a multimodal model and asks for a verbatim transcript."""

    def __init__(self, settings: ProviderSettings) -> None:
        self.name = f"{settings.name}:{settings.stt_model or settings.model}"
        self._model = settings.stt_model or settings.model
        self._client = OpenAI(
            api_key=settings.api_key,
            base_url=settings.base_url,
            timeout=_TIMEOUT_SECONDS,
            max_retries=1,
        )

    def transcribe(self, clip: AudioClip, language: str | None = None) -> Transcript:
        """Transcribe one recording."""
        if len(clip.data) > _MAX_INLINE_BYTES:
            msg = f"Audio is {len(clip.data)} bytes; the limit is {_MAX_INLINE_BYTES}"
            raise AudioError(msg)
        prompt = _PROMPT if language is None else f"{_PROMPT} Expected language code: {language}."
        encoded = base64.b64encode(clip.data).decode("ascii")
        messages: Any = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "input_audio",
                        "input_audio": {"data": encoded, "format": clip.format},
                    },
                ],
            }
        ]
        try:
            completion = self._client.chat.completions.create(
                model=self._model, temperature=0, messages=messages
            )
        except openai.OpenAIError as exc:
            msg = f"{self.name} transcription failed: {exc}"
            raise AudioError(msg) from exc
        if not completion.choices:
            msg = f"{self.name} returned no choices"
            raise AudioError(msg)
        return Transcript((completion.choices[0].message.content or "").strip(), self.name)
