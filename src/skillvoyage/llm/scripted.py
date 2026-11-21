"""A scripted model for tests and the offline demo.

It replays a fixed list of replies, so agent loops can be exercised and shown with no API key.
"""

from collections.abc import Sequence
from typing import Any

from skillvoyage.errors import LLMError
from skillvoyage.llm.base import ChatMessage, LLMResponse, ToolCall, ToolSpec


def tool_call(name: str, call_id: str | None = None, **arguments: Any) -> LLMResponse:
    """Build a reply in which the model calls a single tool."""
    return LLMResponse(tool_calls=(ToolCall(call_id or f"call_{name}", name, dict(arguments)),))


def say(text: str) -> LLMResponse:
    """Build a final text reply."""
    return LLMResponse(content=text)


class ScriptedLLM:
    """Returns pre-written replies in order and records every request it receives."""

    def __init__(self, replies: Sequence[LLMResponse]) -> None:
        self._replies = list(replies)
        self._position = 0
        self.requests: list[tuple[tuple[ChatMessage, ...], tuple[ToolSpec, ...]]] = []
        self.temperatures: list[float | None] = []

    @property
    def remaining(self) -> int:
        """Number of scripted replies not yet used."""
        return len(self._replies) - self._position

    def chat(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSpec] = (),
        *,
        json_mode: bool = False,
        temperature: float | None = None,
    ) -> LLMResponse:
        """Return the next scripted reply."""
        self.temperatures.append(temperature)
        self.requests.append((tuple(messages), tuple(tools)))
        if self._position >= len(self._replies):
            msg = "ScriptedLLM ran out of scripted replies"
            raise LLMError(msg)
        reply = self._replies[self._position]
        self._position += 1
        return reply
