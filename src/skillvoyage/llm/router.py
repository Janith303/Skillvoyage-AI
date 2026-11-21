"""Fallback routing across several providers."""

import logging
from collections.abc import Sequence

from skillvoyage.errors import LLMError
from skillvoyage.llm.base import ChatMessage, LLMClient, LLMResponse, ToolSpec

_LOG = logging.getLogger(__name__)


class FallbackLLM:
    """Try each client in order; return the first successful answer.

    Free tiers rate-limit under load, so a competition demo should never depend on one provider.
    """

    def __init__(self, clients: Sequence[LLMClient]) -> None:
        if not clients:
            msg = "FallbackLLM needs at least one client"
            raise ValueError(msg)
        self._clients = tuple(clients)

    def chat(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSpec] = (),
        *,
        json_mode: bool = False,
        temperature: float | None = None,
    ) -> LLMResponse:
        """Return the first successful reply, or raise if every client fails."""
        errors: list[str] = []
        for client in self._clients:
            try:
                return client.chat(messages, tools, json_mode=json_mode, temperature=temperature)
            except LLMError as exc:
                _LOG.warning("LLM client failed, trying next: %s", exc)
                errors.append(str(exc))
        msg = "All LLM providers failed: " + " | ".join(errors)
        raise LLMError(msg)
