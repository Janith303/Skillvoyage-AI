"""Fallback routing across speech-to-text providers."""

import logging
from collections.abc import Sequence

from skillvoyage.audio.base import AudioClip, SpeechToText, Transcript
from skillvoyage.errors import AudioError

_LOG = logging.getLogger(__name__)


class FallbackSTT:
    """Try each speech-to-text provider in order; return the first successful transcript."""

    name = "fallback"

    def __init__(self, clients: Sequence[SpeechToText]) -> None:
        if not clients:
            msg = "FallbackSTT needs at least one client"
            raise ValueError(msg)
        self._clients = tuple(clients)

    def transcribe(self, clip: AudioClip, language: str | None = None) -> Transcript:
        """Return the first successful transcript, or raise if every provider fails."""
        errors: list[str] = []
        for client in self._clients:
            try:
                return client.transcribe(clip, language)
            except AudioError as exc:
                _LOG.warning("Speech-to-text provider failed, trying next: %s", exc)
                errors.append(str(exc))
        msg = "All speech-to-text providers failed: " + " | ".join(errors)
        raise AudioError(msg)
