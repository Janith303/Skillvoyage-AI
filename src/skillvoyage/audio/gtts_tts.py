"""Text-to-speech with gTTS, plus an on-disk cache so repeated lines cost nothing.

Caching matters for a live demo: the tourist's scripted lines are spoken instantly and keep
working if the network drops.
"""

import hashlib
import io
from pathlib import Path
from typing import Final

from gtts import gTTS, gTTSError

from skillvoyage.audio.base import AudioClip
from skillvoyage.errors import AudioError

# gTTS needs a regional code for Chinese; the others match our two-letter codes.
_GTTS_LANGUAGES: Final[dict[str, str]] = {
    "de": "de",
    "ru": "ru",
    "zh": "zh-CN",
    "si": "si",
    "ta": "ta",
    "en": "en",
}


class GttsSpeaker:
    """Speaks text with Google Translate's voice. Free; supports every language we need."""

    def __init__(self, cache_dir: Path | None = None) -> None:
        self._cache_dir = cache_dir

    def _cache_file(self, text: str, language: str) -> Path | None:
        if self._cache_dir is None:
            return None
        digest = hashlib.sha256(f"{language}\n{text}".encode()).hexdigest()[:32]
        return self._cache_dir / f"{language}-{digest}.mp3"

    def synthesize(self, text: str, language: str) -> AudioClip:
        """Return MP3 audio for the text, from the cache when possible."""
        if not text.strip():
            msg = "Cannot speak empty text"
            raise AudioError(msg)
        code = _GTTS_LANGUAGES.get(language)
        if code is None:
            msg = f"Unsupported speech language {language!r}; use one of {sorted(_GTTS_LANGUAGES)}"
            raise AudioError(msg)

        cached = self._cache_file(text, language)
        if cached is not None and cached.is_file():
            return AudioClip(cached.read_bytes(), "mp3")

        buffer = io.BytesIO()
        try:
            gTTS(text=text, lang=code).write_to_fp(buffer)
        except (gTTSError, OSError) as exc:
            msg = f"gTTS failed for language {language!r}: {exc}"
            raise AudioError(msg) from exc
        data = buffer.getvalue()
        if cached is not None:
            cached.parent.mkdir(parents=True, exist_ok=True)
            cached.write_bytes(data)
        return AudioClip(data, "mp3")
