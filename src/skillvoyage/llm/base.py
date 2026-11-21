"""Provider-neutral message, tool and client types."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol

Role = Literal["system", "user", "assistant", "tool"]


@dataclass(frozen=True, slots=True)
class ToolCall:
    """A request from the model to run one tool."""

    id: str
    name: str
    arguments: dict[str, Any]
    raw: dict[str, Any] | None = None
    """The provider's copy of this call. Gemini 3 needs its thought signature sent back."""


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """One message in a conversation."""

    role: Role
    content: str = ""
    tool_calls: tuple[ToolCall, ...] = ()
    tool_call_id: str | None = None


@dataclass(frozen=True, slots=True)
class ToolSpec:
    """A tool the model may call; ``parameters`` is a JSON Schema object."""

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True, slots=True)
class LLMResponse:
    """The model's reply: final text, tool calls, or both."""

    content: str = ""
    tool_calls: tuple[ToolCall, ...] = ()


class LLMClient(Protocol):
    """Anything that can answer a chat request, optionally calling tools."""

    def chat(
        self,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSpec] = (),
        *,
        json_mode: bool = False,
        temperature: float | None = None,
    ) -> LLMResponse:
        """Send a conversation and return the model's reply.

        Raises:
            LLMError: If the provider call fails or returns unusable output.
        """
        ...
