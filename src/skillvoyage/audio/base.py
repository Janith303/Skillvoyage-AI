"""Provider-neutral audio types."""

from dataclasses import dataclass
from typing import Protocol

_MIME_TYPES = {
    "wav": "audio/wav",
    "mp3": "audio/mpeg",
    "ogg": "audio/ogg",
    "webm": "audio/webm",
    "mp4": "audio/mp4",
    "m4a": "audio/mp4",
}


@dataclass(frozen=True, slots=True)
class AudioClip:
    """Encoded audio bytes plus their format (file extension without the dot)."""

    data: bytes
    format: str = "wav"

    @property
    def mime_type(self) -> str:
        """The MIME type to use when playing or uploading the clip."""
        return _MIME_TYPES.get(self.format, "application/octet-stream")


@dataclass(frozen=True, slots=True)
class Transcript:
    """What a speech-to-text provider heard."""

    text: str
    provider: str


class SpeechToText(Protocol):
    """Anything that can turn a recording into text."""

    name: str

    def transcribe(self, clip: AudioClip, language: str | None = None) -> Transcript:
        """Transcribe a recording.

        Args:
            clip: The recording.
            language: Two-letter code of the expected language (for example ``"de"``); a hint
                that usually improves accuracy.

        Raises:
            AudioError: If transcription fails or the audio is unusable.
        """
        ...


class TextToSpeech(Protocol):
    """Anything that can speak text aloud."""

    def synthesize(self, text: str, language: str) -> AudioClip:
        """Return spoken audio for the text in the given two-letter language.

        Raises:
            AudioError: If synthesis fails.
        """
        ...
